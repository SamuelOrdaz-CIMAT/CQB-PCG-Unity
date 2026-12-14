"""C01-R2: prospective C01 comparison with the wider placement search (activity revision r5).

It reuses tools/c01_study.py without modifying it. Order: environment check (the 90 original
C01 geometries must be regenerated identically), freeze of the protocol before any new
generation, generation, Unity calibration, Unity evaluation, summary. Outputs are never
overwritten: each run needs a new folder.

    python tools/c01_r2.py --output output/c01_r2_<fecha> --unity "C:/Program Files/Unity/Hub/Editor/2022.3.62f3/Editor/Unity.exe"
"""
from pathlib import Path
import argparse, json, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
import c01_study as base  # noqa: E402

ORIGINAL = ROOT / 'docs/c01_r2/revision1/summary.json'
ORIGINAL_SHA = 'adead3a80a2ecddba1fd8cee30ddd40989dbcb459811456bc8e80ac7bc289b6f'


def environment_check(out: Path):
    """Regenerate the original 90 C01 inputs and compare their geometry fingerprints."""
    import numpy as np
    from tools.benchmark_algorithms import _run_generation
    if base.sha(ORIGINAL) != ORIGINAL_SHA:
        raise ValueError('El resumen de C01-R1 no coincide con el original.')
    original = base.load(ORIGINAL)['cases']
    rows = []
    for case in original:
        np.random.seed(case['seed'])
        rooms, corridors, doors, _, _, _ = _run_generation(case['seed'], {'MAP_SIZE': 20.0}, case['algorithm'])
        fp = base.geometry_fingerprint(dict(rooms=rooms, corridors=corridors, doors=doors))
        rows.append(dict(caseId=case['caseId'], same=fp == case['geometry_sha256']))
    same = sum(r['same'] for r in rows)
    result = dict(original_summary=str(ORIGINAL.relative_to(ROOT).as_posix()), original_sha256=base.sha(ORIGINAL),
                  cases=len(rows), identical=same, python=sys.version, rows=rows)
    base.save(out / 'environment_check.json', result)
    print('environment check:', same, 'of', len(rows), flush=True)
    if same != len(rows):
        raise SystemExit('This environment does not regenerate the original C01 geometries.')


def freeze_r2(args):
    base.freeze(args)
    out = args.output.resolve()
    protocol = base.load(out / 'protocol.json')
    protocol.update(
        revision='C01_comparison_20m_r2',
        previous_revision='C01_comparison_20m_r1 (seeds 2000-2029; result kept as reported)',
        activity_revision='desktop_r5_wider_placement_20261212',
        search=('CQBDesktopActivity.Prepare r5: doors sorted by id; first the r4 candidates (0.85/1.15/1.45 m on the '
                'A-door line, four 1.6 m control offsets for B), then a fixed grid of 0.60-3.00 m in 0.15 m steps at '
                '0, +-10, +-20, +-30 and +-40 degrees, and B control offsets of 1.0-3.0 m in eight directions. '
                'Same grid for all methods; no method-specific retries.'),
        reason=('The r1 diagnosis (docs/diagnostico_C01) found that the five Shape Grammar failures stopped '
                'because the fixed distances left no valid free position behind doors into 1.2 m branch corridors or '
                'past the open door leaf. R2 tests the corrected search prospectively on seeds never used before.'),
        sample_rationale=('One hundred new seeds per method (3000-3099), never used in earlier runs; a bounded '
                          'engineering comparison, not a population estimate.'),
    )
    protocol['policy'] = protocol['policy'] + [
        'The r1 result (25 of 30 for Shape Grammar) is not replaced; R2 is reported as a separate revision.',
        'Seeds 2000-2029 are excluded because their r1 outcomes were already known.',
    ]
    protocol['files'].append(dict(path=Path(__file__).resolve().relative_to(ROOT).as_posix(), sha256=base.sha(Path(__file__).resolve())))
    base.save(out / 'protocol.json', protocol)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--unity', type=Path)
    p.add_argument('--check-only', action='store_true', help='Verificar las 90 geometrías de R1 sin usar Unity.')
    p.add_argument('--seeds', type=int, default=100)
    p.add_argument('--seed-start', type=int, default=3000)
    p.add_argument('--project', type=Path, default=next((d for d in (ROOT/'unity/CQBFlow', ROOT/'Unity/CQBFlow') if d.is_dir()), ROOT/'unity/CQBFlow'))
    p.add_argument('--scene', default='Assets/Scenes/CQBFlow.unity')
    p.add_argument('--timeout', type=int, default=3600)
    args = p.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit('Use a new output directory; previous attempts are immutable.')
    if args.check_only:
        environment_check(out)
        return
    if not args.unity or not args.unity.is_file():
        p.error("Indica --unity o usa --check-only.")
    import tempfile
    with tempfile.TemporaryDirectory() as check:
        environment_check(Path(check))
        freeze_r2(args)
        (out / 'environment_check.json').write_bytes((Path(check) / 'environment_check.json').read_bytes())
    args.mode = 'calibrate'; base.unity(args)
    base.generate(args)
    args.mode = 'evaluate'; base.unity(args)
    base.summarize(args)


if __name__ == '__main__':
    main()
