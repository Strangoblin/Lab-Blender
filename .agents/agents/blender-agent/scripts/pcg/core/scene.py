"""Small explicit scene helpers; no operators, saves, or implicit active edits."""
import math


def union_bounds(bounds):
    records = list(bounds)
    if not records:
        raise ValueError('At least one bounding box is required')
    if any(len(record) != 2 or any(len(vector) != 3 for vector in record)
           or any(not math.isfinite(float(value)) for vector in record for value in vector)
           or any(record[0][axis] > record[1][axis] for axis in range(3)) for record in records):
        raise ValueError('Invalid finite minimum/maximum bounding box')
    return [[min(record[0][axis] for record in records) for axis in range(3)],
            [max(record[1][axis] for record in records) for axis in range(3)]]


def aim_camera(camera, target):
    """Orient the caller's explicit camera; do not change the active scene."""
    from mathutils import Vector
    if camera.type != 'CAMERA':
        raise ValueError('Expected a camera object')
    direction = Vector(target) - camera.location
    if direction.length_squared == 0:
        raise ValueError('Camera and target coincide')
    camera.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
