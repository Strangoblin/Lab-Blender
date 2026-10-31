"""Independently inspect saved batch-3 reference prototypes without generators.

Only semantic collections, mesh data and finite geometric probes are read. The
candidate is never saved. Contacting closed attachments retain separate vertices;
coordinate-coincident faces are counted as diagnostics, not globally welded.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, write_json
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.qa.quality import coordinate_faces

ROOT = project_root()
REPORT_ROOT = 'Data/261006-PCG/reports/batch3'
REQUIRED_ROLES = {'body', 'base', 'essential', 'roof', 'windows', 'doors'}
DIAGNOSTIC_LIMIT = 12


def _finite_vector(value, size=3):
    return (isinstance(value, (list, tuple)) and len(value) == size
            and all(type(v) in (int, float) and math.isfinite(v) for v in value))


def _decode(collection, key, expected):
    raw = collection.get(key)
    if not isinstance(raw, str):
        raise ValueError('Missing JSON property: ' + key)
    value = json.loads(raw)
    if not isinstance(value, expected):
        raise ValueError('Wrong JSON property type: ' + key)
    return value


def _bounds(points):
    return [[min(p[k] for p in points) for k in range(3)],
            [max(p[k] for p in points) for k in range(3)]]


def _bounds_equal(left, right, tolerance=3e-5):
    return (isinstance(left, list) and len(left) == 2
            and all(_finite_vector(side) for side in left)
            and all(abs(a-b) <= tolerance
                    for x, y in zip(left, right) for a, b in zip(x, y)))


def mesh_audit(obj):
    """Match quality.audit_mesh's tests with linear component discovery.

    The general historical auditor repeatedly finds min(remaining). That is
    expensive for thousands of intentionally separate sash bars. This reader
    visits each vertex/edge once and preserves directed-edge consistency,
    manifold-vertex, degenerate-face and signed-volume checks per component.
    """
    import bmesh
    mesh = obj.data
    points = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
    finite = all(math.isfinite(float(c)) for point in points for c in point)
    result = {'object': obj.name, 'vertices': len(mesh.vertices),
              'edges': len(mesh.edges), 'faces': len(mesh.polygons), 'finite': finite,
              'nonempty': bool(mesh.vertices) and bool(mesh.polygons),
              'materials': [material.name if material else None for material in mesh.materials],
              'invalid_material_faces': sum(
                  polygon.material_index >= len(mesh.materials)
                  or mesh.materials[polygon.material_index] is None
                  for polygon in mesh.polygons),
              'unsupported_modifiers': [modifier.type for modifier in obj.modifiers],
              'has_shape_keys': mesh.shape_keys is not None,
              'linked_datablock': obj.library is not None or mesh.library is not None}
    if not result['nonempty'] or not finite:
        result.update(component_count=0, closed_outward=False, component_failures=[],
                      bounds=None, passed=False)
        return result, None
    result['bounds'] = _bounds(points)
    duplicates = coordinate_faces(mesh)
    result['coordinate_faces'] = {
        key: duplicates[key] for key in ('duplicate_faces', 'duplicate_groups',
                                        'same_direction_groups', 'rounding_decimal_places')}
    result['coordinate_faces']['examples'] = [
        {'face_indices': row['face_indices'][:8], 'same_orientation': row['same_orientation']}
        for row in duplicates['groups'][:DIAGNOSTIC_LIMIT]]
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        parents = list(range(len(bm.verts)))

        def root(index):
            while parents[index] != index:
                parents[index] = parents[parents[index]]
                index = parents[index]
            return index

        for edge in bm.edges:
            a, b = (root(v.index) for v in edge.verts)
            if a != b:
                parents[b] = a
        groups = {}
        for vertex in bm.verts:
            key = root(vertex.index)
            if key not in groups:
                groups[key] = {'vertices': 0, 'edges': 0, 'faces': 0,
                    'nonmanifold': 0, 'nonmanifold_vertices': 0, 'inconsistent': 0,
                    'degenerate': 0, 'loose': 0, 'signed_volume': 0.0,
                    'bounds': [list(points[vertex.index]), list(points[vertex.index])],
                    '_anchor': points[vertex.index]}
            row = groups[key]
            row['vertices'] += 1
            row['nonmanifold_vertices'] += not vertex.is_manifold
            row['loose'] += not vertex.link_faces
            point = points[vertex.index]
            for k in range(3):
                row['bounds'][0][k] = min(row['bounds'][0][k], float(point[k]))
                row['bounds'][1][k] = max(row['bounds'][1][k], float(point[k]))
        for edge in bm.edges:
            row = groups[root(edge.verts[0].index)]
            row['edges'] += 1
            row['nonmanifold'] += not edge.is_manifold
            row['inconsistent'] += edge.is_manifold and not edge.is_contiguous
        for face in bm.faces:
            row = groups[root(face.verts[0].index)]
            row['faces'] += 1
            area = face.calc_area()
            row['degenerate'] += not math.isfinite(area) or area <= 1e-10
            anchor = row['_anchor']
            a = points[face.verts[0].index] - anchor
            for index in range(1, len(face.verts)-1):
                b = points[face.verts[index].index] - anchor
                c = points[face.verts[index+1].index] - anchor
                row['signed_volume'] += float(a.dot(b.cross(c))) / 6.0
        for row in groups.values():
            del row['_anchor']
            row['closed_outward'] = bool(row['faces']) and row['signed_volume'] > 1e-11 and all(
                row[key] == 0 for key in ('nonmanifold', 'nonmanifold_vertices',
                                        'inconsistent', 'degenerate', 'loose'))
        rows = sorted(groups.values(), key=lambda row: tuple(row['bounds'][0]))
        failed = [row for row in rows if not row['closed_outward']]
        result.update(component_count=len(rows), failed_component_count=len(failed),
            closed_outward=bool(rows) and not failed,
            topology_totals={key: sum(row[key] for row in rows) for key in
                ('nonmanifold', 'nonmanifold_vertices', 'inconsistent', 'degenerate', 'loose')},
            signed_volume_range=[min(row['signed_volume'] for row in rows),
                                 max(row['signed_volume'] for row in rows)],
            component_failures=failed[:DIAGNOSTIC_LIMIT],
            component_examples=rows[:min(4, DIAGNOSTIC_LIMIT)])
    finally:
        bm.free()
    result['passed'] = (result['closed_outward'] and result['invalid_material_faces'] == 0
        and result['coordinate_faces']['same_direction_groups']==0
        and not result['unsupported_modifiers'] and not result['has_shape_keys']
        and not result['linked_datablock'])
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons(points, [list(p.vertices) for p in mesh.polygons],
                               all_triangles=False) if result['closed_outward'] else None
    return result, tree


def run_probe(probe, objects, trees):
    from mathutils import Vector
    if not isinstance(probe, dict):
        return {'passed': False, 'error': 'Probe must be a JSON object'}
    result = {'name': probe.get('name'), 'expect': probe.get('expect'),
              'roles': probe.get('roles'), 'passed': False}
    roles = probe.get('roles')
    if not isinstance(result['name'], str) or not result['name']:
        result['error'] = 'Probe name must be a nonempty string'
    elif result['expect'] not in ('clear', 'hit'):
        result['error'] = 'Probe expect must be clear or hit'
    elif not isinstance(roles, list) or not roles or any(not isinstance(r, str) for r in roles):
        result['error'] = 'Probe requires a nonempty role list'
    elif len(roles) != len(set(roles)) or any(role not in objects for role in roles):
        result['error'] = 'Probe contains duplicate or absent roles'
    elif not _finite_vector(probe.get('origin')) or not _finite_vector(probe.get('direction')):
        result['error'] = 'Probe vectors must be finite XYZ arrays'
    elif type(probe.get('distance')) not in (int, float) or not math.isfinite(probe['distance']) or probe['distance'] <= 0:
        result['error'] = 'Probe distance must be finite and positive'
    elif Vector(probe['direction']).length <= 1e-10:
        result['error'] = 'Probe direction must have nonzero length'
    else:
        result.update(origin=probe['origin'], direction=probe['direction'], distance=probe['distance'])
        hits = []
        for role in roles:
            for obj in objects[role]:
                tree = trees.get(obj.name)
                if tree is None:
                    result['error'] = 'Cannot cast against an invalid or empty mesh: ' + obj.name
                    return result
                hit, normal, face, distance = tree.ray_cast(Vector(probe['origin']),
                    Vector(probe['direction']).normalized(), float(probe['distance']))
                if hit is not None:
                    hits.append({'object': obj.name, 'role': role, 'face': int(face),
                                 'position': list(hit), 'distance': float(distance)})
        result['nearest_hit'] = min(hits, key=lambda row: row['distance']) if hits else None
        result['passed'] = bool(hits) if result['expect'] == 'hit' else not hits
        if result['passed'] and 'expected_hit_z' in probe:
            expected = probe['expected_hit_z']
            result['expected_hit_z'] = expected
            result['passed'] = (type(expected) in (int,float) and math.isfinite(expected)
                and result['nearest_hit'] is not None
                and abs(result['nearest_hit']['position'][2]-expected)<=1e-4)
        if not result['passed']:
            result['error'] = 'Finite geometric probe did not match its declared expectation'
    return result


def support_contacts(metadata, objects):
    """Check declared column centres against separate actual column/slab BVHs.

    Bounds identify candidate components only. Finite centre rays measure the
    column top and soffit separately; this is not a structural load analysis.
    """
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    declarations = metadata.get('support_contacts',[])
    if not declarations:
        return []
    if not isinstance(declarations,list):
        return [{'passed':False,'error':'Support contacts must be a list'}]
    components = []
    for obj in objects.get('essential',[]):
        points = [obj.matrix_world@v.co for v in obj.data.vertices]
        parents = list(range(len(points)))
        def root(v):
            while parents[v]!=v:
                parents[v]=parents[parents[v]]; v=parents[v]
            return v
        for edge in obj.data.edges:
            a,b = (root(v) for v in edge.vertices)
            parents[b]=a
        faces = defaultdict(list)
        for polygon in obj.data.polygons:
            faces[root(polygon.vertices[0])].append(list(polygon.vertices))
        for polygons in faces.values():
            indices = sorted({v for face in polygons for v in face})
            remap = {v:i for i,v in enumerate(indices)}
            local_points = [points[v] for v in indices]
            local_faces = [[remap[v] for v in face] for face in polygons]
            components.append({'bounds':_bounds(local_points),'points':local_points,'faces':local_faces})
    results=[]
    for index,row in enumerate(declarations):
        record={'index':index,'passed':False}
        if (not isinstance(row,dict) or not _finite_vector(row.get('center_xy'),2)
                or any(type(row.get(k)) not in (int,float) or not math.isfinite(row[k])
                       for k in ('bottom_z','top_z')) or row['top_z']<=row['bottom_z']):
            record['error']='Invalid finite support declaration'; results.append(record); continue
        x,y=row['center_xy']; low,high=row['bottom_z'],row['top_z']
        def covers(c):
            return c['bounds'][0][0]+1e-5<x<c['bounds'][1][0]-1e-5 and c['bounds'][0][1]+1e-5<y<c['bounds'][1][1]-1e-5
        if 'segments' in row:
            # A declared segmented support is checked segment by segment. The
            # previous single-shaft contract below remains unchanged.
            segments = row['segments']
            if (not isinstance(segments,list) or not segments or
                    any(not _finite_vector(pair,2) or pair[1]<=pair[0] for pair in segments) or
                    abs(segments[0][0]-low)>1e-4 or abs(segments[-1][1]-high)>1e-4 or
                    any(abs(a[1]-b[0])>1e-4 for a,b in zip(segments,segments[1:]))):
                record['error']='Invalid contiguous support segments'; results.append(record); continue
            segment_rows=[]
            for bottom,top in segments:
                candidates=[c for c in components if covers(c) and
                    abs(c['bounds'][0][2]-bottom)<1e-4 and abs(c['bounds'][1][2]-top)<1e-4 and
                    all(c['bounds'][1][axis]-c['bounds'][0][axis]<2.5 for axis in (0,1))]
                part={'expected_z':[bottom,top],'candidates':len(candidates),'passed':False}
                if len(candidates)==1:
                    c=candidates[0]; tree=BVHTree.FromPolygons(c['points'],c['faces'],all_triangles=False)
                    bh=tree.ray_cast(Vector((x,y,bottom-.1)),Vector((0,0,1)),top-bottom+.2)
                    th=tree.ray_cast(Vector((x,y,top+.1)),Vector((0,0,-1)),top-bottom+.2)
                    part['passed']=bool(bh[0] is not None and th[0] is not None and
                        abs(bh[0].z-bottom)<1e-4 and abs(th[0].z-top)<1e-4)
                segment_rows.append(part)
            soffit=row.get('slab_bottom_z')
            slabs=[c for c in components if type(soffit) in (int,float) and math.isfinite(soffit) and
                   covers(c) and abs(c['bounds'][0][2]-soffit)<1e-4 and
                   c['bounds'][1][0]-c['bounds'][0][0]>2 and c['bounds'][1][1]-c['bounds'][0][1]>2]
            contact=False
            if len(slabs)==1:
                c=slabs[0]; st=BVHTree.FromPolygons(c['points'],c['faces'],all_triangles=False)
                sh=st.ray_cast(Vector((x,y,soffit-.1)),Vector((0,0,1)),.2)
                contact=bool(sh[0] is not None and abs(sh[0].z-soffit)<1e-4 and high>=soffit-1e-4)
            record.update(segments=segment_rows,slab_candidates=len(slabs),slab_bottom_z=soffit,
                          passed=all(part['passed'] for part in segment_rows) and contact)
            if not record['passed']:
                record['error']='Actual segmented column/slab contact failed'
            results.append(record); continue
        columns=[c for c in components if covers(c) and abs(c['bounds'][0][2]-low)<.3
                 and abs(c['bounds'][1][2]-high)<.3 and c['bounds'][1][2]-c['bounds'][0][2]>(high-low)*.7]
        slabs=[c for c in components if covers(c) and abs(c['bounds'][0][2]-high)<.4
               and c['bounds'][1][2]-c['bounds'][0][2]<1
               and c['bounds'][1][0]-c['bounds'][0][0]>2 and c['bounds'][1][1]-c['bounds'][0][1]>2]
        record['center_xy']=[x,y]
        if not columns or not slabs:
            record['error']='Actual column/slab component candidate missing'; results.append(record); continue
        column=min(columns,key=lambda c:abs(c['bounds'][1][2]-high))
        slab=min(slabs,key=lambda c:abs(c['bounds'][0][2]-high))
        ct=BVHTree.FromPolygons(column['points'],column['faces'],all_triangles=False)
        st=BVHTree.FromPolygons(slab['points'],slab['faces'],all_triangles=False)
        ch=ct.ray_cast(Vector((x,y,high+.6)),Vector((0,0,-1)),high-low+1)
        sh=st.ray_cast(Vector((x,y,high-.6)),Vector((0,0,1)),2)
        if ch[0] is None or sh[0] is None:
            record['error']='Column top or slab underside ray missed'
        else:
            column_top,slab_bottom=float(ch[0].z),float(sh[0].z)
            record.update(column_top_z=column_top,slab_bottom_z=slab_bottom,
                gap_z=slab_bottom-column_top,column_bounds=column['bounds'],slab_bounds=slab['bounds'])
            record['passed']=column_top>=slab_bottom-1e-4 and abs(column_top-high)<.3
            if not record['passed']:
                record['error']='Actual column stops below slab'
        results.append(record)
    return results


def inspect_collection(collection):
    identity = collection.get('b3_prototype_id')
    result = {'collection': collection.name, 'id': identity, 'errors': [], 'parts': {}, 'probes': []}
    errors = result['errors']
    for key in ('b3_prototype_id', 'title', 'category', 'style'):
        value = collection.get(key)
        if not isinstance(value, str) or not value:
            errors.append('Missing string property: ' + key)
        elif key != 'b3_prototype_id':
            result[key] = value
    if collection.library is not None:
        errors.append('Prototype collection is externally linked')
    try:
        declared_bounds = _decode(collection, 'bounds', list)
        metadata = _decode(collection, 'metadata', dict)
        probes = _decode(collection, 'probes', list)
        if not metadata:
            errors.append('Prototype metadata is empty')
        result['metadata_keys'] = sorted(metadata)
        if not probes:
            errors.append('No declared geometric probes')
    except (ValueError, TypeError) as exc:
        errors.append(str(exc))
        result['passed'] = False
        return result
    objects, trees, all_bounds = defaultdict(list), {}, []
    for obj in sorted(collection.all_objects, key=lambda item: item.name):
        if obj.type != 'MESH':
            if obj.get('ref_part'):
                errors.append('Role object is not a mesh: ' + obj.name)
            continue
        role = obj.get('ref_part')
        if not isinstance(role, str) or not role:
            errors.append('Prototype mesh has no semantic role: ' + obj.name)
            continue
        if obj.get('b3_prototype_id') != identity:
            errors.append('Object prototype identity mismatch: ' + obj.name)
        objects[role].append(obj)
        try:
            audit, tree = mesh_audit(obj)
        except Exception as exc:
            audit, tree = {'object': obj.name, 'passed': False,
                           'error': type(exc).__name__ + ': ' + str(exc)}, None
        result['parts'].setdefault(role, []).append(audit)
        trees[obj.name] = tree
        if audit.get('bounds') is not None:
            all_bounds.extend(audit['bounds'])
        if not audit['passed']:
            errors.append('Part geometry failed: ' + obj.name)
    contract=metadata.get('geometry_contract')
    if contract is None:
        required_roles=REQUIRED_ROLES
    elif contract=='pcg.batch3-classic-office-reference/v1':
        # This reference groups entry infill under windows and granite cladding
        # with its hosted bays; six explicit roles are its actual decomposition.
        required_roles={'body','essential','windows','ornament','roof','site'}
    else:
        errors.append('Unsupported geometry contract: '+str(contract))
        required_roles=REQUIRED_ROLES
    missing = sorted(required_roles-set(objects))
    if missing:
        errors.append('Missing necessary roles: ' + ', '.join(missing))
    body_components = sum(row.get('component_count', 0) for row in result['parts'].get('body', []))
    result['body_component_count'] = body_components
    if body_components != 1:
        errors.append('Body must be one connected closed exterior; found ' + str(body_components)
                      + ' components. See bounded body component examples for location and size.')
    if all_bounds:
        actual_bounds = _bounds(all_bounds)
        result.update(declared_bounds=declared_bounds, actual_bounds=actual_bounds)
        if not _bounds_equal(declared_bounds, actual_bounds):
            errors.append('Declared prototype bounds differ from actual world-space mesh bounds')
    else:
        errors.append('No valid prototype geometry bounds')
    names = [probe['name'] for probe in probes
             if isinstance(probe, dict) and isinstance(probe.get('name'), str)]
    if len(set(names)) != len(names):
        errors.append('Duplicate geometric probe names')
    result['probes'] = [run_probe(probe, objects, trees) for probe in probes]
    if any(not row['passed'] for row in result['probes']):
        errors.append('One or more finite geometric probes failed')
    result['support_contacts']=support_contacts(metadata,objects)
    if any(not row['passed'] for row in result['support_contacts']):
        errors.append('One or more actual column/slab centre contacts failed')
    result['passed'] = not errors
    return result


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--expected-count', type=int, default=6)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.expected_count <= 0:
        raise ValueError('Expected count must be positive')
    candidate = resolve_project_path(args.candidate, ROOT)
    if not candidate.is_file() or candidate.suffix.lower() != '.blend':
        raise ValueError('Candidate must be an existing project .blend file')
    report_path = output_path(args.report, root=ROOT, allowed_root=REPORT_ROOT,
                              protected=(candidate, Path(__file__)))
    before = file_record(candidate)
    report = {'schema': 'pcg.batch3-independent-study-qa/v1',
        'created_utc': datetime.now(timezone.utc).isoformat(), 'candidate': before,
        'reader': file_record(Path(__file__)),
        'quality_diagnostics': file_record(Path(__file__).with_name('quality.py')),
        'blender': {'version': bpy.app.version_string,
                    'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')},
        'expected_count': args.expected_count, 'cases': [], 'passed': False,
        'limitations': [
            'Closed component topology and finite rays do not prove engineering load capacity.',
            'Coincident closed attachment faces are diagnosed, not automatically rejected or welded.',
            'Declared finite probes sample necessary spaces; they do not certify every hidden contact.',
            'The reader imports no study generator and never saves the candidate.']}
    started = time.perf_counter()
    try:
        bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
        collections = sorted((collection for collection in bpy.data.collections
                              if collection.get('b3_prototype_id')),
                             key=lambda collection: collection.name)
        report['prototype_count'] = len(collections)
        ids = [collection.get('b3_prototype_id') for collection in collections]
        report['duplicate_ids'] = [key for key, count in Counter(ids).items() if count > 1]
        report['cases'] = [inspect_collection(collection) for collection in collections]
        report['failed_cases'] = sum(not row['passed'] for row in report['cases'])
        report['passed'] = (len(collections) == args.expected_count
                            and not report['duplicate_ids'] and report['failed_cases'] == 0)
    except Exception as exc:
        report['error'] = type(exc).__name__ + ': ' + str(exc)
    after = file_record(candidate)
    report['candidate_after'] = after
    report['candidate_bytes_unchanged'] = before == after
    report['passed'] = report['passed'] and report['candidate_bytes_unchanged']
    report['elapsed_seconds'] = time.perf_counter()-started
    write_json(report_path, report)
    print('__STUDY_QA__', json.dumps({key: report.get(key) for key in
          ('passed', 'prototype_count', 'failed_cases', 'elapsed_seconds')}), flush=True)
    if not report['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
