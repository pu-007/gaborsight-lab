"""Orchestrate the independent P2 quality commands with selectable groups.

Groups can run separately (fast PR smoke, focused protocol replay) or in
parallel on a machine with spare capacity. Evidence is written under one
destination directory with per-group logs and summary.json. The existing
Lab CI steps remain unchanged; see docs/quality-matrix.md for CI guidance.
"""
import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TESTS = Path(__file__).resolve().parent

GROUPS = {
    'smoke': ['quality_smoke.py'],
    'cross-mode': ['quality_cross_mode.py'],
    'resilience': ['quality_resilience.py'],
    'tabs': ['quality_tabs.py'],
    'a11y': ['quality_a11y.py'],
    'visual': ['quality_visual.py'],
    'config': ['config_browser.py'],
    'history': ['history_browser.py'],
    'backup': ['backup_browser.py'],
    'integration': ['integration_acceptance.py'],
}
NEEDS_STAMP = {'smoke', 'cross-mode', 'resilience', 'tabs', 'backup', 'integration'}
ALIASES = {
    'quick': ['smoke', 'a11y'],
    'all': list(GROUPS),
}
ESTIMATES = {
    'smoke': '~20 s (two protocols)',
    'cross-mode': '~4-5 min (13 routes, two slots, restart)',
    'resilience': '~1-2 min (7 fault scenarios)',
    'tabs': '~1-2 min (7 concurrency scenarios)',
    'a11y': '~1 min',
    'visual': '~2-3 min (4 modes x 2 viewports + 4K/zoom/narrow)',
    'config': '~1 min (config page, training entry, two viewports)',
    'history': '~3-4 min (full history, charts, trends, corrupt index)',
    'backup': '~1 min (preview/import/rollback/migration)',
    'integration': '~2-3 min (cross-module scenarios A-E)',
}


def expand(groups):
    names = []
    for item in groups:
        for name in ALIASES.get(item, [item]):
            if name not in GROUPS:
                raise SystemExit(f'unknown group: {name}')
            if name not in names:
                names.append(name)
    return names


def command_for(group, args, dest):
    script = TESTS / GROUPS[group][0]
    subdest = dest / group
    command = [sys.executable, '-B', str(script),
               str(args.root), str(subdest)]
    if group in NEEDS_STAMP:
        command += ['--stamp', str(args.stamp)]
    if group == 'tabs':
        command += ['--expect-fixed']
    if group == 'visual' and args.webp_out:
        command += ['--webp-out', str(args.webp_out)]
    return command


def run_group(group, args, dest):
    log_path = dest / f'{group}.log'
    started = time.time()
    with log_path.open('w', encoding='utf-8') as log:
        completed = subprocess.run(
            command_for(group, args, dest), stdout=log,
            stderr=subprocess.STDOUT, text=True)
    duration = time.time() - started
    print(f'{group}: {"ok" if completed.returncode == 0 else "FAILED"} '
          f'({duration:.1f}s) log={log_path}', flush=True)
    if completed.returncode != 0:
        tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()[-30:]
        for line in tail:
            print(f'  {line}')
    return group, {
        'exit_code': completed.returncode,
        'seconds': round(duration, 2),
        'log': str(log_path),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, nargs='?')
    parser.add_argument('destination', type=Path, nargs='?')
    parser.add_argument('--stamp', type=Path)
    parser.add_argument('--groups', default='all',
                        help='comma-separated group names; aliases: quick, all')
    parser.add_argument('--parallel', type=int, default=1)
    parser.add_argument('--webp-out', type=Path)
    parser.add_argument('--list', action='store_true')
    args = parser.parse_args()
    if args.list:
        for name, estimate in ESTIMATES.items():
            print(f'{name}: {estimate}')
        return
    if args.root is None or args.destination is None:
        raise SystemExit('root and destination are required')
    groups = expand([item.strip() for item in args.groups.split(',')
                     if item.strip()])
    if any(group in NEEDS_STAMP for group in groups) and not args.stamp:
        raise SystemExit('--stamp is required for groups: '
                         + ', '.join(sorted(g for g in groups
                                            if g in NEEDS_STAMP)))
    args.destination.mkdir(parents=True, exist_ok=True)
    started = time.time()
    results = {}
    if args.parallel > 1 and len(groups) > 1:
        with ThreadPoolExecutor(max_workers=args.parallel) as pool:
            futures = [pool.submit(run_group, group, args, args.destination)
                       for group in groups]
            for future in futures:
                group, result = future.result()
                results[group] = result
    else:
        for group in groups:
            group, result = run_group(group, args, args.destination)
            results[group] = result
    summary = {
        'root': str(args.root),
        'stamp': str(args.stamp) if args.stamp else None,
        'groups': results,
        'seconds': round(time.time() - started, 2),
        'ok': all(item['exit_code'] == 0 for item in results.values()),
    }
    (args.destination / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(f'summary: {args.destination / "summary.json"} '
          f'({summary["seconds"]}s, ok={summary["ok"]})')
    if not summary['ok']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
