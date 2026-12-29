"""Write complete screenshot manifests for Lab browser evidence roots.

Every directory containing PNG captures gets a ``case.json`` with sorted
``screenshots`` and ``files`` lists; the root gets ``summary.json`` with the
same registration for every case. Scanning the actual capture directory keeps
late screenshots such as ``00-entry``, ``07-history`` and ``08-all-invalid``
registered without a hand-maintained list.
"""

import argparse
import json
from pathlib import Path


def case_directories(root):
    found = []
    for directory in sorted(path for path in root.rglob('*') if path.is_dir()):
        pngs = sorted(path.name for path in directory.glob('*.png'))
        if pngs:
            found.append((directory, pngs))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    summary_cases = []
    total = 0
    for directory, pngs in case_directories(root):
        relative = directory.relative_to(root).as_posix()
        files = sorted(
            path.relative_to(directory).as_posix()
            for path in directory.rglob('*') if path.is_file()
        )
        case = {
            'case': relative,
            'screenshots': pngs,
            'files': files,
        }
        meta_path = directory / 'meta.json'
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text())
                case['meta_keys'] = sorted(meta)
            except ValueError:
                pass
        (directory / 'case.json').write_text(
            json.dumps(case, indent=2, ensure_ascii=False) + '\n')
        summary_cases.append(dict(case, screenshot_count=len(pngs)))
        total += len(pngs)
    summary = {
        'root': root.name,
        'case_count': len(summary_cases),
        'screenshot_count': total,
        'cases': summary_cases,
    }
    (root / 'summary.json').write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
    print(f'Registered {total} screenshots across {len(summary_cases)} cases')


if __name__ == '__main__':
    main()
