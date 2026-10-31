"""Offline regression checks: no Blender process, live TCP, or .blend writes."""

import ast
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from types import ModuleType
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / ".agents" / "agents" / "blender-agent" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import blender_runtime as runtime
import append_node_group
import connect_blender
import mcp_send
import pre_op_save
import read_scene


class BlenderScriptIOTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.dict(os.environ, {}, clear=True))
        # Unexpected I/O in a test must fail rather than reach a real editor.
        self.enterContext(mock.patch.object(runtime.socket, "create_connection", side_effect=AssertionError("Live TCP is forbidden in offline tests")))
        self.enterContext(mock.patch.object(runtime.subprocess, "run", side_effect=AssertionError("Real subprocesses are forbidden in offline tests")))

    def test_paths_and_endpoint_use_environment_and_explicit_overrides(self):
        self.assertEqual(runtime.PROJECT_ROOT, ROOT)
        self.assertEqual(runtime.blend_file(), ROOT / "Library.blend")
        with mock.patch.dict(os.environ, {"BLENDER_FILE": "Data/user's file.blend", "BLENDER_HOST": "editor.example", "BLENDER_PORT": "1234"}):
            self.assertEqual(runtime.blend_file(), ROOT / "Data" / "user's file.blend")
            self.assertEqual(runtime.blend_file("override.blend"), ROOT / "override.blend")
            self.assertEqual(runtime.endpoint(), ("editor.example", 1234))
            self.assertEqual(runtime.endpoint("localhost", 9876), ("localhost", 9876))
        with self.assertRaises(ValueError):
            runtime.endpoint(port=0)

    def test_executable_override_path_lookup_and_missing_executable(self):
        with mock.patch.dict(os.environ, {"BLENDER_EXE": "custom-blender"}), mock.patch.object(runtime.Path, "is_file", return_value=False), mock.patch.object(runtime.shutil, "which", return_value="/tools/custom-blender") as lookup:
            self.assertEqual(runtime.blender_executable(), "/tools/custom-blender")
            lookup.assert_called_once_with("custom-blender")
        with mock.patch.object(runtime.shutil, "which", return_value=None), mock.patch.object(runtime, "_windows_blender", return_value=None):
            with self.assertRaisesRegex(FileNotFoundError, "Set BLENDER_EXE"):
                runtime.blender_executable()

    def test_tcp_request_handles_split_unicode_response_and_closes_socket(self):
        connection = mock.MagicMock()
        payload = json.dumps({"status": "ok", "result": {"name": "节点"}}, ensure_ascii=False).encode("utf-8") + b"\0"
        connection.recv.side_effect = [payload[:10], payload[10:]]
        connection.__enter__.return_value = connection
        with mock.patch.object(runtime.socket, "create_connection", return_value=connection) as connect:
            response = mcp_send.ask("import bpy\nresult = {}", timeout=9, host="test-host", port=4321)
        self.assertEqual(response["result"]["name"], "节点")
        connect.assert_called_once_with(("test-host", 4321), timeout=9)
        request = connection.sendall.call_args.args[0]
        self.assertTrue(request.endswith(b"\0"))
        self.assertEqual(json.loads(request[:-1]), {"type": "execute", "code": "import bpy\nresult = {}", "strict_json": True})
        connection.__exit__.assert_called_once()

    def test_tcp_eof_without_terminator_is_an_error(self):
        connection = mock.MagicMock()
        connection.__enter__.return_value = connection
        connection.recv.side_effect = [b'{"status": "ok"}', b""]
        with mock.patch.object(runtime.socket, "create_connection", return_value=connection):
            with self.assertRaisesRegex(ConnectionError, "NUL-terminated"):
                runtime.mcp_request("result = {}")
        connection.__exit__.assert_called_once()

    def test_background_parser_accepts_multiline_json_and_trailing_logs(self):
        completed = subprocess.CompletedProcess([], 0, "Blender startup\n__RESULT__{\n  \"scene\": \"测试\",\n  \"objects\": []\n}\nBlender quit\n", "")
        with mock.patch.object(runtime, "blender_executable", return_value="mock-blender"), mock.patch.object(runtime.subprocess, "run", return_value=completed) as run:
            result = runtime.run_background("print('probe')", target=ROOT / "Library.blend")
        self.assertEqual(result, {"scene": "测试", "objects": []})
        self.assertEqual(run.call_args.args[0][:3], ["mock-blender", "--background", str(ROOT / "Library.blend")])

    def test_background_process_failure_and_timeout_are_reported(self):
        with mock.patch.object(runtime, "blender_executable", return_value="mock-blender"), mock.patch.object(runtime.subprocess, "run", return_value=subprocess.CompletedProcess([], 2, "", "broken")):
            with self.assertRaisesRegex(RuntimeError, "code 2: broken"):
                runtime.run_background("pass")
        with mock.patch.object(runtime, "blender_executable", return_value="mock-blender"), mock.patch.object(runtime.subprocess, "run", side_effect=subprocess.TimeoutExpired("mock-blender", 60)):
            with self.assertRaisesRegex(RuntimeError, "background process failed"):
                runtime.run_background("pass")

    def test_scene_cli_uses_source_argument_and_target_override(self):
        with mock.patch.object(read_scene, "read_scene", return_value={"scene": "Scene"}) as read, redirect_stdout(io.StringIO()):
            self.assertEqual(read_scene.main(["--json", "source.blend"]), 0)
            read.assert_called_with("source.blend", blender=None)
            self.assertEqual(read_scene.main(["source.blend", "--target", "other.blend", "--json"]), 0)
            read.assert_called_with("other.blend", blender=None)

    def test_append_generated_code_quotes_paths_names_and_rename(self):
        name, rename = "Group's Name", "New ' Name"
        with mock.patch.object(append_node_group, "run_background", return_value={"status": "ok"}) as run:
            append_node_group.append_node_group("Data/source's file.blend", name, rename=rename)
        module = ast.parse(run.call_args.args[0])
        values = {node.targets[0].id: node.value.value for node in module.body
                  if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Constant)}
        self.assertEqual(values["source"], str(ROOT / "Data" / "source's file.blend"))
        self.assertEqual(values["group_name"], name)
        self.assertEqual(values["new_name"], rename)

    def test_connection_probe_imports_bpy(self):
        with mock.patch.object(connect_blender, "mcp_request", return_value={"status": "ok"}) as request:
            connect_blender.test_mcp()
        self.assertIn("import bpy", request.call_args.args[0])

    def test_local_process_check_distinguishes_successful_absence_from_failure(self):
        with mock.patch.object(runtime.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as run:
            self.assertEqual(connect_blender.check_blender_process(), "")
        if os.name == "nt":
            self.assertIn("$ErrorActionPreference = 'Stop'", run.call_args.args[0][-1])
            self.assertNotIn("SilentlyContinue", run.call_args.args[0][-1])
        with mock.patch.object(runtime.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "denied")):
            self.assertTrue(connect_blender.check_blender_process().startswith("Process check failed:"))

    def test_sender_unwraps_legacy_bpy_script_before_mcp_execution(self):
        legacy = ROOT / ".claude" / "scripts" / "add_subsurf_apply.py"
        with mock.patch.object(mcp_send, "ask", return_value={"status": "ok"}) as send, redirect_stdout(io.StringIO()):
            self.assertEqual(mcp_send.main([str(legacy)]), 0)
        self.assertIn(repr((SCRIPTS / "add_subsurf_apply.py").read_text(encoding="utf-8")), send.call_args.args[0])
        self.assertNotIn("runpy", send.call_args.args[0])

    def test_sender_runs_main_guard_and_preserves_future_imports(self):
        code = "from __future__ import annotations\nif __name__ == '__main__':\n    result = {'ran': True}\n"
        with mock.patch.object(mcp_send.Path, "read_text", return_value=code):
            wrapped = mcp_send.file_code(ROOT / "custom-helper.py")
        namespace = {"__name__": "addon_namespace"}
        exec(compile(wrapped, "offline-test", "exec"), namespace)
        self.assertEqual(namespace["result"], {"ran": True})

    def test_sender_requires_explicit_remote_file_for_file_dependent_code(self):
        code = "result = {'path': __file__, 'module': __name__}"
        with mock.patch.object(mcp_send.Path, "read_text", return_value=code):
            with self.assertRaisesRegex(ValueError, "path on the Blender host"):
                mcp_send.file_code(ROOT / "custom-helper.py")
            wrapped = mcp_send.file_code(ROOT / "custom-helper.py", remote_file="/remote/shared/custom-helper.py")
        namespace = {}
        with mock.patch.object(sys, "path", list(sys.path)):
            exec(compile(wrapped, "offline-test", "exec"), namespace)
        self.assertEqual(namespace["result"], {"path": "/remote/shared/custom-helper.py", "module": "__main__"})

    def test_pasting_legacy_wrapper_without_file_reports_canonical_path(self):
        code = (ROOT / ".claude" / "scripts" / "add_subsurf_apply.py").read_text(encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "Copy the canonical .agents/agents/blender-agent/scripts/add_subsurf_apply.py"):
            exec(compile(code, "pasted-wrapper", "exec"), {"__name__": "__main__"})

    def _precheck(self, responses, args=None, process_result=None):
        output = io.StringIO()
        with mock.patch.object(pre_op_save, "mcp_send", side_effect=responses), mock.patch.object(pre_op_save, "check_blender_process", return_value=process_result) as process, redirect_stdout(output):
            exit_code = pre_op_save.main(args or [])
        return exit_code, json.loads(output.getvalue()), process

    def test_precheck_rejects_inner_save_failure(self):
        query = {"status": "ok", "result": {"file_open": str(ROOT / "Library.blend"), "is_same_file": True, "is_dirty": True}}
        save = {"status": "ok", "result": {"status": "error", "message": "disk full"}}
        code, result, _ = self._precheck([query, save])
        self.assertEqual(code, 1)
        self.assertEqual(result["action"], "manual_resolve")
        self.assertIn("disk full", result["reason"])

    def test_precheck_accepts_only_confirmed_save(self):
        query = {"status": "ok", "result": {"file_open": str(ROOT / "Library.blend"), "is_same_file": True, "is_dirty": True}}
        code, result, _ = self._precheck([query, {"status": "ok", "result": {"status": "ok", "saved": True}}])
        self.assertEqual((code, result["action"]), (0, "saved_then_proceed"))
        code, result, _ = self._precheck([query, {"status": "ok", "result": {"status": "ok"}}])
        self.assertEqual((code, result["action"]), (1, "manual_resolve"))

    def test_precheck_mcp_error_needs_confirmed_absence_of_local_editor(self):
        response = {"status": "error", "message": "connection failed"}
        code, result, _ = self._precheck([response], process_result="")
        self.assertEqual((code, result["action"]), (0, "proceed_background"))
        for process_result in ("123 Blender", "Process check failed: unavailable"):
            code, result, _ = self._precheck([response], process_result=process_result)
            self.assertEqual((code, result["action"]), (1, "manual_resolve"))
        code, result, process = self._precheck([response], ["--host", "remote-editor"], process_result="")
        self.assertEqual((code, result["action"]), (1, "manual_resolve"))
        process.assert_not_called()

    def test_precheck_rejects_incomplete_query_and_quotes_target(self):
        code, result, _ = self._precheck([{"status": "ok", "result": {}}])
        self.assertEqual((code, result["action"]), (1, "manual_resolve"))
        with mock.patch.object(pre_op_save, "mcp_send", return_value={"status": "ok", "result": {"file_open": "", "is_same_file": False, "is_dirty": False}}) as request, redirect_stdout(io.StringIO()):
            self.assertEqual(pre_op_save.main(["Data/user's file.blend"]), 1)
        ast.parse(request.call_args.args[0])

    def test_precheck_different_mcp_file_does_not_establish_other_instance_state(self):
        query = {"status": "ok", "result": {"file_open": "other.blend", "is_same_file": False, "is_dirty": False}}
        code, result, _ = self._precheck([query])
        self.assertEqual((code, result["action"]), (1, "manual_resolve"))
        self.assertIn("another Blender instance", result["reason"])

    def test_legacy_module_exports_layout_sender_and_builder(self):
        legacy = ROOT / ".claude" / "scripts"
        sender = runpy.run_path(str(legacy / "mcp_send.py"), run_name="legacy_sender")
        self.assertTrue(callable(sender["ask"]))
        layout = runpy.run_path(str(legacy / "layout_node_tree.py"), run_name="legacy_layout")
        self.assertEqual(layout["layout_tree"](type("EmptyTree", (), {"nodes": []})()), (0, 0))
        with mock.patch.dict(sys.modules, {"bpy": ModuleType("bpy")}):
            builder = runpy.run_path(str(legacy / "build_voronoi_fill.py"), run_name="legacy_builder")
        self.assertEqual(builder["GROUP_NAME"], "Dense Voronoi Fill")
        self.assertTrue(callable(builder["build_graph"]))


if __name__ == "__main__":
    unittest.main()
