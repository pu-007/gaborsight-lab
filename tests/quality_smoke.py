"""Fast smoke / focused protocol replay on real browser downloads.

Default runs one Science-session route (single-a) and one fixed-demo route
(clear-demo) in about 20 seconds. Use --modes with comma-separated names from
quality_harness.modes() for focused protocol regression.
"""
import argparse
import json
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser
from quality_harness import (
    RESPONSES_FOUR,
    RESPONSES_SEVEN,
    all_records,
    calibrate,
    export_after_finish,
    modes,
    practice,
    run_session,
    serve,
)
from quality_reference import verify_download


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--stamp', type=Path, required=True)
    parser.add_argument('--modes', default='single-a,clear-demo',
                        help='comma-separated mode names')
    args = parser.parse_args()
    stamp = json.loads(args.stamp.read_text())
    args.destination.mkdir(parents=True, exist_ok=True)
    specs = modes()
    flows = []
    for name in [item.strip() for item in args.modes.split(',') if item.strip()]:
        spec = specs[name]
        flows.append((name, RESPONSES_SEVEN if spec['session']
                      else RESPONSES_FOUR))
    with serve(args.root) as origin, headless_browser() as browser:
        context = browser.new_context(
            viewport={'width': 1440, 'height': 900}, device_scale_factor=1,
            accept_downloads=True)
        errors = []
        page = context.new_page()
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('console', lambda msg: errors.append(msg.text)
                if msg.type == 'error' else None)
        try:
            page.goto(origin + '/')
            for name, responses in flows:
                spec = specs[name]
                before = all_records(page)
                page.goto(origin + spec['url'])
                assert all_records(page) == before
                calibrate(page, dpr=1)
                expect(page.locator('#trial-phase')).to_have_text('等待练习')
                practice(page, spec)
                assert all_records(page) == before
                run_session(page, spec, responses,
                            dest=args.destination / name, download=False)
                files = export_after_finish(
                    page, spec, args.destination / name)
                verify_download(
                    spec, files['json'], files['csv'], stamp=stamp,
                    width=1440, height=900, dpr=1)
                print(f'smoke {name}: ok', flush=True)
            assert not errors, errors
        finally:
            context.close()
    print('quality smoke: ok')


if __name__ == '__main__':
    main()
