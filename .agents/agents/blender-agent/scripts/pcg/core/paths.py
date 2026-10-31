"""Canonical project paths and explicit output boundaries (no filesystem writes)."""
from pathlib import Path, PureWindowsPath


def project_root(start=None):
    """Find the shared Lab-B root, never the process's working directory."""
    path = Path(start or __file__).resolve()
    if not path.is_dir():
        path = path.parent
    for candidate in (path, *path.parents):
        if (candidate / 'AGENTS.md').is_file() and (candidate / '.agents/README.md').is_file():
            return candidate
    raise ValueError('No Lab-B project root above ' + str(path))


def repository_path(root, relative):
    """Resolve portable repository records; reject ambiguous or escaping names."""
    raw = str(relative)
    path = Path(raw)
    if not raw or '\\' in raw or path.is_absolute() or PureWindowsPath(raw).drive:
        raise ValueError('Expected a portable relative repository path: ' + raw)
    resolved = (Path(root).resolve() / path).resolve()
    if not resolved.is_relative_to(Path(root).resolve()):
        raise ValueError('Repository path escapes project: ' + raw)
    return resolved


def resolve_project_path(value, root=None):
    """Allow an explicit absolute path only when it still resolves inside root."""
    root = Path(root).resolve() if root is not None else project_root()
    raw = str(value)
    path = Path(raw)
    if PureWindowsPath(raw).drive and not path.is_absolute():
        raise ValueError('Foreign/drive-relative path: ' + raw)
    if not path.is_absolute():
        return repository_path(root, raw)
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError('Path escapes project: ' + raw)
    return resolved


def relative_path(value, root=None):
    root = Path(root).resolve() if root is not None else project_root()
    return resolve_project_path(value, root).relative_to(root).as_posix()


def output_path(value, *, allowed_root, root=None, protected=(),
                suffixes=('.json',), overwrite=False):
    """Check exact output scope, source collisions and extension before writing.

    Canonical resolution checks existing parent links too. A concurrent parent
    replacement remains outside this helper's scope; callers own one timeline.
    """
    root = Path(root).resolve() if root is not None else project_root()
    allowed = resolve_project_path(allowed_root, root)
    target = resolve_project_path(value, root)
    if target == allowed or not target.is_relative_to(allowed):
        raise ValueError('Output escapes designated output directory: ' + str(target))
    if target.suffix.lower() not in {suffix.lower() for suffix in suffixes}:
        raise ValueError('Output extension is not permitted: ' + str(target))
    if any(target == resolve_project_path(source, root) for source in protected):
        raise ValueError('Output collides with a protected source: ' + str(target))
    if target.exists() and (not overwrite or not target.is_file()):
        raise FileExistsError('Output already exists: ' + str(target))
    return target
