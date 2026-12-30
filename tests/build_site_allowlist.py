"""End-to-end allowlist checks for scripts/build-site.mbtx.

Each case copies the required build inputs into a private temporary fixture
directory (never the working tree), optionally injects extra/missing/replaced
files there, runs `moonx scripts/build-site.mbtx`, and removes the fixture.

Usage (after `moon build`, or with a synthetic web.js fallback):
  python -B tests/build_site_allowlist.py
  python -B tests/build_site_allowlist.py --moonx /path/to/moonx
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Independent fixed contract for the 12 base + gallery entry/manifest files
# (33 total). Deliberately not derived from a directory scan or the manifest.
EXPECTED_FILES = sorted([
    'LICENSE',
    'THIRD-PARTY.md',
    'build-info.js',
    'gallery/assets/branding/gaborsight-lab.png',
    'gallery/assets/branding/gaborsight-science.png',
    'gallery/assets/branding/gaborsight-workspace.png',
    'gallery/assets/experiments/clear-contrast.webp',
    'gallery/assets/experiments/crowding-frame.webp',
    'gallery/assets/experiments/moving-frame.webp',
    'gallery/assets/experiments/single-frame.webp',
    'gallery/assets/experiments/triplet-preview.png',
    'gallery/assets/figures/benchmark-scaling.svg',
    'gallery/assets/figures/csf-synthetic.svg',
    'gallery/assets/figures/lab-history-trend.webp',
    'gallery/assets/figures/staircase-robustness.svg',
    'gallery/assets/figures/staircase-trajectory.svg',
    'gallery/assets/figures/weibull-curves.svg',
    'gallery/assets/gabor/science-gabor-2cpd-0deg.png',
    'gallery/assets/gabor/science-gabor-2p5cpd-30deg.png',
    'gallery/assets/gabor/science-gabor-4cpd-90deg.png',
    'gallery/assets/manifest.json',
    'gallery/gallery.css',
    'gallery/gallery.js',
    'gallery/index.html',
    'history.css',
    'home.css',
    'index.html',
    'lab.css',
    'third-party/rabbita-LICENSE.txt',
    'third-party/science-LICENSE.txt',
    'ui-tokens.css',
    'version.json',
    'web.js',
])

BASE_SOURCES = [
    'moon.mod',
    'index.html',
    'lab.css',
    'history.css',
    'home.css',
    'ui-tokens.css',
    'LICENSE',
    'cmd/web/science_stamp.mbt',
    'docs/licenses/Apache-2.0.txt',
    'scripts/build-site.mbtx',
]


def copy_required_file(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.exists():
        shutil.copy2(source, target)
    else:
        # CI runs script unit tests before `moon build`; keep this integration
        # harness independent of the artifact while still exercising output.
        if target.name == 'web.js':
            target.write_text('globalThis.__syntheticBuild = true;\n', encoding='utf-8')
        else:
            target.write_text('synthetic fixture placeholder\n', encoding='utf-8')


def make_template(root):
    root.mkdir(parents=True)
    for name in BASE_SOURCES:
        copy_required_file(REPO / name, root / name)
    built = REPO / '_build/js/debug/build/cmd/web/web.js'
    copy_required_file(built, root / '_build/js/debug/build/cmd/web/web.js')
    science_license = (
        REPO / '.mooncakes/pu-007/gaborsight-science/LICENSE')
    copy_required_file(
        science_license,
        root / '.mooncakes/pu-007/gaborsight-science/LICENSE')
    shutil.copytree(REPO / 'gallery', root / 'gallery')


def site_files(output):
    if not output.exists():
        return None
    return sorted(
        path.relative_to(output).as_posix()
        for path in output.rglob('*') if path.is_file())


def run_build(fixture, moonx, output_name='_site'):
    return subprocess.run(
        [moonx, 'scripts/build-site.mbtx', '--output', output_name,
         '--commit', 'local-test'],
        cwd=fixture, text=True, capture_output=True, timeout=180,
        env={**os.environ, 'NO_COLOR': '1'})


def combined(result):
    return (result.stdout + '\n' + result.stderr).strip()


def fresh_case(tmp, template, name):
    case = tmp / name
    shutil.copytree(template, case)
    return case


def expect_failure(case, moonx, output_name, needles, label):
    result = run_build(case, moonx, output_name)
    if result.returncode == 0:
        raise AssertionError(
            f'{label}: build unexpectedly succeeded:\n{combined(result)}')
    text = combined(result)
    for needle in needles:
        if needle not in text:
            raise AssertionError(
                f'{label}: missing {needle!r} in output:\n{text}')
    output = case / output_name
    files = site_files(output)
    if files is not None:
        raise AssertionError(
            f'{label}: failed build should not create output: {files}')
    return text


def run_cases(moonx):
    with tempfile.TemporaryDirectory(prefix='gs-build-site-') as raw:
        tmp = Path(raw)
        template = tmp / 'template'
        make_template(template)
        passed = []

        # 1. Clean build must produce exactly the 33 fixed names.
        case = fresh_case(tmp, template, 'clean')
        result = run_build(case, moonx)
        if result.returncode != 0:
            raise AssertionError(
                f'clean build failed ({result.returncode}):\n{combined(result)}')
        files = site_files(case / '_site')
        if files != EXPECTED_FILES:
            raise AssertionError(
                f'clean build file list differs:\nmissing: '
                f'{sorted(set(EXPECTED_FILES) - set(files or []))}\n'
                f'unexpected: {sorted(set(files or []) - set(EXPECTED_FILES))}')
        if '33 files' not in combined(result):
            raise AssertionError(
                f'clean build did not report 33 files:\n{combined(result)}')
        passed.append('clean 33-file build matches independent allowlist')

        # 2. Extra CSS in gallery root must fail and stay out of output.
        case = fresh_case(tmp, template, 'extra-root-css')
        (case / 'gallery/p6-allowlist-probe.css').write_text(
            '/* synthetic probe */\n', encoding='utf-8')
        text = expect_failure(
            case, moonx, '_site_probe_css',
            ['unexpected', 'gallery/p6-allowlist-probe.css'],
            'extra gallery root CSS')
        passed.append('extra gallery root CSS rejected before output')

        # 3. Extra file inside an asset directory must fail.
        case = fresh_case(tmp, template, 'extra-asset')
        (case / 'gallery/assets/figures/extra-probe.svg').write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"/>\n', encoding='utf-8')
        expect_failure(
            case, moonx, '_site_probe_asset',
            ['unexpected', 'gallery/assets/figures/extra-probe.svg'],
            'extra gallery asset')
        passed.append('extra gallery asset file rejected')

        # 4. Missing required gallery entry and manifest asset must fail.
        case = fresh_case(tmp, template, 'missing-css')
        (case / 'gallery/gallery.css').unlink()
        expect_failure(
            case, moonx, '_site_missing_css',
            ['missing', 'gallery/gallery.css'], 'missing gallery CSS')
        case = fresh_case(tmp, template, 'missing-asset')
        (case / 'gallery/assets/figures/csf-synthetic.svg').unlink()
        expect_failure(
            case, moonx, '_site_missing_asset',
            ['missing', 'gallery/assets/figures/csf-synthetic.svg'],
            'missing manifest asset')
        case = fresh_case(tmp, template, 'missing-base')
        (case / 'lab.css').unlink()
        expect_failure(
            case, moonx, '_site_missing_base',
            ['Missing required file: lab.css'], 'missing base resource')
        passed.append('missing required gallery/base files rejected')

        # 5. Same file count with one replaced path must fail.
        case = fresh_case(tmp, template, 'replaced-path')
        old = case / 'gallery/assets/figures/csf-synthetic.svg'
        new = case / 'gallery/assets/figures/csf-synthetic-renamed.svg'
        old.rename(new)
        expect_failure(
            case, moonx, '_site_replaced_path',
            ['missing', 'gallery/assets/figures/csf-synthetic.svg',
             'unexpected', 'gallery/assets/figures/csf-synthetic-renamed.svg'],
            'equal-count wrong path')
        passed.append('equal-count wrong asset path rejected')

        # 6. Existing output residue must not leak into the rebuilt site.
        case = fresh_case(tmp, template, 'residue')
        output = case / '_site'
        (output / 'gallery').mkdir(parents=True)
        (output / 'stale.css').write_text('.stale {}\n', encoding='utf-8')
        (output / 'gallery/old.html').write_text('old\n', encoding='utf-8')
        result = run_build(case, moonx)
        if result.returncode != 0:
            raise AssertionError(
                f'residue rebuild failed:\n{combined(result)}')
        files = site_files(output)
        if files != EXPECTED_FILES:
            raise AssertionError(
                f'residue output differs: unexpected '
                f'{sorted(set(files or []) - set(EXPECTED_FILES))}')
        passed.append('existing output residue removed before rebuild')

        # 7. Unsafe manifest path is rejected even if directory is otherwise clean.
        case = fresh_case(tmp, template, 'unsafe-manifest')
        manifest = case / 'gallery/assets/manifest.json'
        original = manifest.read_text(encoding='utf-8')
        manifest.write_text(
            original.replace('"assets": [', '"assets": [\n    {"path": "../escape.png"},', 1),
            encoding='utf-8')
        expect_failure(
            case, moonx, '_site_unsafe_manifest',
            ['Unsafe gallery manifest asset path'], 'unsafe manifest path')
        passed.append('unsafe manifest path rejected')

        return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--moonx', default='moonx')
    args = parser.parse_args()
    passed = run_cases(args.moonx)
    for item in passed:
        print(f'PASS {item}')
    print(f'build-site allowlist checks: {len(passed)}/{len(passed)} passed')


if __name__ == '__main__':
    try:
        main()
    except AssertionError as error:
        print(f'FAIL {error}', file=sys.stderr)
        raise SystemExit(1)
