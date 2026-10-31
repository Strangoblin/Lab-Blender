"""Fit one bounded, endpoint-fixed cubic to traceable trunk/asset centerlines.

``fit_curve`` is a deterministic NumPy-only function: input coordinates are
returned in their original coordinate system and units.  This module never
imports bpy, edits a blend, adds random offsets, or evaluates runtime geometry.
The CLI fits the existing derived trunk library, verifies its source identities,
and writes an exclusive evidence report.  GN builders compile the four controls
as constants; Python is not needed to evaluate a saved generator.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
DATA = ROOT / 'Data/261018-PCG-Plants'
LIBRARY = DATA / 'generated-trunk-data/prototypes-v1/library.json'
REPORT = DATA / 'experiments/bezier-cone-v1/reports/fit-random-v1/data-fit.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _basis(t):
    t = np.asarray(t, dtype=float)
    return np.column_stack(((1. - t) ** 3, 3. * t * (1. - t) ** 2,
                            3. * t * t * (1. - t), t ** 3))


def evaluate_cubic(controls, t):
    """Evaluate explicit absolute P0/P1/P2/P3 at the supplied parameter array."""
    return _basis(np.atleast_1d(t)) @ np.asarray(controls, dtype=float)


def _derivatives(controls, t):
    p = np.asarray(controls, dtype=float)
    t = np.asarray(t, dtype=float)[:, None]
    first = 3. * ((1. - t) ** 2 * (p[1] - p[0])
                  + 2. * (1. - t) * t * (p[2] - p[1])
                  + t * t * (p[3] - p[2]))
    second = 6. * ((1. - t) * (p[2] - 2. * p[1] + p[0])
                   + t * (p[3] - 2. * p[2] + p[1]))
    return first, second


def _clean(points):
    p = np.asarray(points, dtype=float)
    if p.ndim != 2 or p.shape[0] < 2 or p.shape[1] < 3 or not np.isfinite(p).all():
        raise ValueError('Expected finite ordered Nx3 or Nx4 centerline samples')
    p = p[:, :3].copy()
    scale = max(float(np.linalg.norm(np.ptp(p, axis=0))), np.finfo(float).tiny)
    keep = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > scale * 1e-12]
    p = p[keep]
    if len(p) < 2:
        raise ValueError('Zero-length source centerline')
    return p


def _arc_resample(points, count):
    lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
    arc = np.r_[0., np.cumsum(lengths)]
    u = arc / arc[-1]
    target = np.linspace(0., 1., count)
    return np.column_stack([np.interp(target, u, points[:, j]) for j in range(3)]), float(arc[-1])


def _monotone(values):
    """Deterministic isotonic projection; endpoints are fixed separately."""
    blocks = []
    for j, value in enumerate(values):
        blocks.append([float(value), 1., [j]])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            right, left = blocks.pop(), blocks.pop()
            mass = left[1] + right[1]
            blocks.append([(left[0] * left[1] + right[0] * right[1]) / mass,
                           mass, left[2] + right[2]])
    out = np.empty(len(values))
    for value, _, indices in blocks:
        out[indices] = value
    out = np.clip(out, 0., 1.)
    out[0], out[-1] = 0., 1.
    return out


def closest_parameters(controls, points, grid_count=513):
    """Dense-seeded bounded Newton projection; geometric residual is approximate."""
    controls, points = np.asarray(controls, float), np.asarray(points, float)[:, :3]
    grid = np.linspace(0., 1., grid_count)
    dense = evaluate_cubic(controls, grid)
    distance2 = np.sum((points[:, None, :] - dense[None, :, :]) ** 2, axis=2)
    nearest = np.argmin(distance2, axis=1)
    t = grid[nearest].copy()
    low, high = np.maximum(0., t - 2. / (grid_count - 1)), np.minimum(1., t + 2. / (grid_count - 1))
    for _ in range(6):
        position = evaluate_cubic(controls, t)
        first, second = _derivatives(controls, t)
        numerator = np.sum((position - points) * first, axis=1)
        denominator = np.sum(first * first + (position - points) * second, axis=1)
        step = np.divide(numerator, denominator, out=np.zeros_like(t), where=np.abs(denominator) > 1e-16)
        t = np.clip(t - step, low, high)
    return t


def _bounded(controls, lateral_limit):
    """Ordered projected handles imply strictly forward motion along the chord."""
    p = np.asarray(controls, float).copy()
    direction = p[3] - p[0]
    length = float(np.linalg.norm(direction))
    unit = direction / length
    along = np.array([np.dot(p[j] - p[0], unit) / length for j in (1, 2)])
    along[0] = np.clip(along[0], .08, .84)
    along[1] = np.clip(along[1], .16, .92)
    if along[1] - along[0] < .08:
        midpoint = np.clip(float(np.mean(along)), .12, .88)
        along = np.array([midpoint - .04, midpoint + .04])
    for j, amount in zip((1, 2), along):
        delta = p[j] - p[0]
        lateral = delta - unit * np.dot(delta, unit)
        lateral_norm = float(np.linalg.norm(lateral))
        if lateral_norm > lateral_limit * length:
            lateral *= lateral_limit * length / lateral_norm
        p[j] = p[0] + unit * amount * length + lateral
    return p


def _bounds_record(controls, lateral_limit):
    p = np.asarray(controls, float)
    chord = p[3] - p[0]
    length = float(np.linalg.norm(chord))
    unit = chord / length
    delta = p[1:3] - p[0]
    along = delta @ unit / length
    lateral = delta - np.outer(delta @ unit, unit)
    lateral_fraction = np.linalg.norm(lateral, axis=1) / length
    return {
        'projected_handle_fractions': along.tolist(),
        'lateral_over_chord': lateral_fraction.tolist(),
        'allowed_projected_fraction': [.08, .92], 'minimum_projected_separation': .08,
        'maximum_lateral_over_chord': lateral_limit,
        'no_chord_direction_reversal': bool(0. < along[0] < along[1] < 1.),
        'satisfied': bool(np.all(along >= .08 - 1e-12) and np.all(along <= .92 + 1e-12)
                          and along[1] - along[0] >= .08 - 1e-12
                          and np.all(lateral_fraction <= lateral_limit + 1e-12)),
    }


def geometric_errors(controls, points):
    """Source-to-cubic nearest errors, in the source's coordinate units."""
    p = _clean(points)
    t = closest_parameters(controls, p)
    residual = np.linalg.norm(evaluate_cubic(controls, t) - p, axis=1)
    return {'sample_count': len(p), 'rms': float(np.sqrt(np.mean(residual * residual))),
            'max': float(np.max(residual)), 'closest_parameters_t': t.tolist(),
            'residuals': residual.tolist(), 'method': '513-sample seeded bounded Newton, approximate closest distance'}


def fit_curve(points, *, sample_count=65, regularization=.01, robust_iterations=5,
              reparameterize_iterations=3, handle_lateral_limit=.35):
    """Fit four controls in input coordinates; endpoints are preserved exactly.

    The objective is uniform-arc weighted least squares plus a ridge penalty
    toward straight-line handles.  Huber IRLS softens local deviations, and
    monotone nearest-point reparameterization reduces arc/t mismatch.  Ordered
    bounded handles prevent chord-direction backtracking.  Return values are
    JSON-compatible and include the final fitting correspondences for an
    independent checker.  A single cubic deliberately cannot restore all bends.
    """
    if not 5 <= int(sample_count) <= 1025 or not 0. <= regularization <= 1.:
        raise ValueError('Invalid sample count or regularization')
    if not 0. < handle_lateral_limit <= 1.:
        raise ValueError('Handle lateral bound must be in (0,1]')
    source = _clean(points)
    observed, arc_length = _arc_resample(source, int(sample_count))
    origin = source[0].copy()
    samples = (observed - origin) / arc_length
    chord = samples[-1] - samples[0]
    chord_length = float(np.linalg.norm(chord))
    if chord_length < 1e-6:
        raise ValueError('Endpoint chord too small for a forward, single-cubic approximation')
    p0, p3 = samples[0].copy(), samples[-1].copy()
    prior = np.vstack((p0 + chord / 3., p0 + chord * (2. / 3.)))
    control = np.vstack((p0, prior, p3))
    t = np.linspace(0., 1., len(samples))
    quadrature = np.ones(len(samples)); quadrature[[0, -1]] = .5
    weights = quadrature.copy()
    last_scale = .001
    for outer in range(int(reparameterize_iterations) + 1):
        basis = _basis(t)
        design = basis[:, 1:3]
        target = samples - basis[:, :1] * p0 - basis[:, 3:] * p3
        for _ in range(max(1, int(robust_iterations))):
            normalized_weights = weights / np.sum(weights)
            lhs = design.T @ (design * normalized_weights[:, None]) + np.eye(2) * regularization
            rhs = design.T @ (target * normalized_weights[:, None]) + prior * regularization
            handles = np.linalg.solve(lhs, rhs)
            control = _bounded(np.vstack((p0, handles, p3)), handle_lateral_limit)
            residual = np.linalg.norm(evaluate_cubic(control, t) - samples, axis=1)
            median = float(np.median(residual))
            mad = float(np.median(np.abs(residual - median)))
            last_scale = max(.001, 1.4826 * mad, median * .25)
            robust = np.minimum(1., 2.5 * last_scale / np.maximum(residual, 1e-15))
            weights = quadrature * robust
        if outer < int(reparameterize_iterations):
            projected = _monotone(closest_parameters(control, samples))
            t = _monotone(.5 * t + .5 * projected)
    absolute = control * arc_length + origin
    absolute[0], absolute[-1] = source[0], source[-1]
    residual = np.linalg.norm(evaluate_cubic(absolute, t) - observed, axis=1)
    rms, maximum = float(np.sqrt(np.mean(residual * residual))), float(np.max(residual))
    source_error = geometric_errors(absolute, source)
    return {
        'controls': absolute.tolist(), 'input_sample_count': len(source),
        'fit_points': observed.tolist(), 'fit_parameters_t': t.tolist(),
        'fit_residuals': residual.tolist(), 'fit_weights': (weights / quadrature).tolist(),
        'metrics': {'rms': rms, 'max': maximum, 'normalized_rms_by_source_arc': rms / arc_length,
                    'normalized_max_by_source_arc': maximum / arc_length,
                    'source_arc_length': arc_length, 'endpoint_chord_length': chord_length * arc_length,
                    'endpoint_max_error': float(max(np.linalg.norm(absolute[0] - source[0]),
                                                    np.linalg.norm(absolute[-1] - source[-1]))),
                    'source_to_cubic': source_error},
        'bounds': _bounds_record(absolute, handle_lateral_limit),
        'method': {'type': 'single endpoint-fixed cubic; regularized Huber weighted least squares',
                   'sample_count': int(sample_count), 'regularization': regularization,
                   'robust_iterations': int(robust_iterations),
                   'reparameterize_iterations': int(reparameterize_iterations),
                   'parameter_initialization': 'normalized accumulated source-polyline arc length',
                   'parameter_refinement': 'monotone projected nearest point, half-step damped',
                   'robust_scale_in_source_arc_units': last_scale,
                   'regularization_prior': 'straight chord handles at 1/3 and 2/3',
                   'endpoint_policy': 'exact input first and last coordinate; never trimmed'},
    }


def read_fit_library(path=LIBRARY):
    """Fit all library entries, retaining honest source/species/scale identity.

    Returned controls use the library's position units: multiply by each entry's
    position_divisor_m for meters.  GN builders must explicitly map these units
    to their asset leader; this function does not invent a whole-tree height.
    """
    path = Path(path).resolve()
    library = json.loads(path.read_text(encoding='utf-8-sig'))
    rows, sources = [], {}
    for entry in library['prototypes']:
        sample_records = entry.get('quality', {}).get('raw_fitted_samples') or entry['samples']
        points = [row['position'] for row in sample_records]
        fitted = fit_curve(points)
        sparse = [row['position'] for row in entry['samples']]
        fitted_sparse = fit_curve(sparse)
        divisor = float(entry['normalization'].get('position_divisor_m', entry['normalization']['vertical_span_m']))
        source = entry['source']
        source_file = DATA / source['file']
        source_sha = sha(source_file)
        if source_sha != source['sha256']:
            raise ValueError('Prototype source SHA mismatch: ' + entry['id'])
        sources[str(source_file.relative_to(ROOT)).replace('\\', '/')] = source_sha
        source_kind = 'asset-derived centerline' if entry['kind'] == 'asset_derived' else 'previously extracted and smoothed measured centerline'
        metric = fitted['metrics']
        rows.append({
            'id': entry['id'], 'label': entry['label'], 'kind': entry['kind'],
            'compatible_keys': entry.get('compatible_keys', []),
            'automatic_keys': entry.get('automatic_keys', []),
            'species': entry.get('species'), 'source': source,
            'normalization': dict(entry['normalization'], position_divisor_m=divisor),
            'controls': fitted['controls'], 'fit': fitted,
            'fit_input': {'description': source_kind, 'count': len(points),
                          'library_field': 'quality.raw_fitted_samples' if entry.get('quality', {}).get('raw_fitted_samples') else 'samples',
                          'positions': points,
                          'not_raw_point_cloud': True},
            'runtime_13_samples_validation': geometric_errors(fitted['controls'], sparse),
            'sparse_13_fit_comparison': {
                'controls': fitted_sparse['controls'], 'metrics': fitted_sparse['metrics'],
                'validation_on_detailed_samples': geometric_errors(fitted_sparse['controls'], points)},
            'physical_error_m': {'rms': metric['rms'] * divisor, 'max': metric['max'] * divisor,
                                 'source_to_cubic_rms': metric['source_to_cubic']['rms'] * divisor,
                                 'source_to_cubic_max': metric['source_to_cubic']['max'] * divisor},
            'limitations': entry.get('quality', {}).get('unsupported', []),
        })
    return {
        'schema': 'pcg-plants.single-cubic-trunk-fits.v1',
        'library': {'path': str(path.relative_to(ROOT)).replace('\\', '/'), 'sha256': sha(path)},
        'fitter': {'path': str(SCRIPT.relative_to(ROOT)).replace('\\', '/'), 'sha256': sha(SCRIPT)},
        'prototype_coordinate_contract': 'Controls retain original library position units; meters=position*position_divisor_m. No implicit recipe mapping.',
        'source_file_sha256': sources, 'prototypes': rows,
        'limits': ['The 33-point inputs are previously extracted/smoothed centerlines, not raw TLS points.',
                   'One bounded cubic simplifies multiple bends; reported residual is not pointwise restoration.',
                   'Scots pine data contains observed stem segments, no measured forks or whole-tree height.',
                   'Oak leader continuity includes previously documented inferred QSM connections; exact oak species is not established.',
                   'Ginkgo uses ASSET-Ginkgo only; no measured Ginkgo dataset is claimed.',
                   'Only automatic_keys determine species pools; asset comparison entries are not additional measured trees.'],
    }


def self_checks():
    """Small numerical checks for this fitter's mathematical contract."""
    t = np.linspace(0., 1., 81)
    straight = np.column_stack((t * 2., t * 0., t * 3.))
    a = fit_curve(straight)
    known = np.array([[0., 0., 0.], [.25, .12, 1.], [-.2, -.08, 2.], [0., 0., 3.]])
    samples = evaluate_cubic(known, t)
    b = fit_curve(samples)
    scale, offset = 7.25, np.array([3., -2., 5.])
    moved = fit_curve(samples * scale + offset)
    duplicate = fit_curve(np.vstack((samples[:20], samples[19], samples[20:])))
    checks = {
        'line_recovered': a['metrics']['max'] < 1e-10,
        'endpoints_fixed': b['metrics']['endpoint_max_error'] == 0.,
        'bounded_and_forward': b['bounds']['satisfied'] and b['bounds']['no_chord_direction_reversal'],
        'small_cubic_residual': b['metrics']['normalized_max_by_source_arc'] < .015,
        'translation_scale_equivariant': bool(np.max(np.abs(np.asarray(moved['controls']) - (np.asarray(b['controls']) * scale + offset))) < 1e-9),
        'consecutive_duplicate_invariant': bool(np.max(np.abs(np.asarray(duplicate['controls']) - np.asarray(b['controls']))) < 1e-10),
        'deterministic': fit_curve(samples)['controls'] == b['controls'],
    }
    if not all(checks.values()):
        raise RuntimeError('Fitter numerical checks failed: ' + json.dumps(checks))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, default=LIBRARY)
    parser.add_argument('--report', type=Path, default=REPORT)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else None)
    if args.report.exists():
        raise FileExistsError(args.report)
    checks = self_checks()
    report = read_fit_library(args.library)
    report['date'] = '2026-10-24'
    report['numerical_checks'] = checks
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
    for row in report['prototypes']:
        print('__CUBIC_DATA_FIT__', row['id'], row['fit_input']['count'],
              json.dumps(row['physical_error_m']), flush=True)
    print('__CUBIC_DATA_FIT_REPORT__', args.report, flush=True)


if __name__ == '__main__':
    main()
