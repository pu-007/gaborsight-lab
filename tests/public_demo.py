"""Public static-site verification for the GaborSight Lab online demo.

Runs against a deployed HTTPS Pages URL or a local built site served under the
Pages subpath. It uses an isolated headless Linux Chromium context, synthetic
answers/calibration, and never touches a desktop browser profile or real data.

Usage:
  python -B tests/public_demo.py https://pu-007.github.io/gaborsight-lab/ \
      --screenshots /tmp/pages-shots
  python -B tests/public_demo.py --site _site --prefix /gaborsight-lab/
  python -B tests/public_demo.py https://pu-007.github.io/gaborsight-lab/ --smoke
"""
import argparse
import contextlib
import hashlib
import json
import mimetypes
import re
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import time
from urllib.parse import urlsplit

from playwright.sync_api import Error as PlaywrightError, expect

from browser import headless_browser
from quality_harness import (
    RESPONSES_SEVEN,
    activate,
    answer_key_for,
    calibrate,
    download,
    exit_fullscreen_to_history,
    modes,
    practice,
    prompt_ready,
    run_session,
    stored,
    wait_presentation,
    wait_stored,
)
from quality_reference import verify_download

LAB_VERSION = '0.6.1'
SCIENCE_VERSION = '0.6.1'
SCIENCE_SHA = (
    'd6a63f908ab72ed85bbd9bf7fa32321c81e66c66c8a26d11174b011db6d270ed'
)
ALLOWED_FILES = {
    'index.html', 'lab.css', 'history.css', 'home.css', 'ui-tokens.css', 'web.js',
    'build-info.js', 'version.json', 'LICENSE', 'THIRD-PARTY.md',
    'third-party/rabbita-LICENSE.txt', 'third-party/science-LICENSE.txt',
    'gallery/index.html', 'gallery/gallery.css', 'gallery/gallery.js',
    'gallery/assets/manifest.json',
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
}

REPRO_FILES = {
    'repro/index.html', 'repro/repro.css', 'repro/app.js', 'repro/engine.js',
    'repro/native.json', 'repro/gabor.js', 'repro/gabor.wasm', 'repro/gabor-gc.wasm',
}

HOME_ENTRY_HREFS = [
    '?mode=single&session=a',
    '?mode=triplet&protocol=contrast&session=a',
    '?mode=triplet&protocol=spacing&session=a',
    '?mode=triplet&protocol=control&session=a',
    '?mode=triplet&protocol=contrast-full&session=a',
    '?mode=triplet&protocol=spacing-full&session=a',
    '?mode=triplet&protocol=control-full&session=a',
    '?mode=clear&session=a',
    '?mode=clear-full&session=a',
    '?mode=moving&session=a',
    '?mode=crowding&session=a',
    '?mode=crowding-direction&session=a',
    '?mode=single&session=a&configure=1',
    '?mode=clear-full&session=a&configure=1',
    '?mode=moving&session=a&configure=1',
    '?mode=crowding&session=a&configure=1',
    '?mode=crowding-direction&session=a&configure=1',
    '?mode=triplet&protocol=contrast-full&session=a&configure=1',
    '?mode=triplet&protocol=spacing-full&session=a&configure=1',
    '?mode=triplet&protocol=control-full&session=a&configure=1',
    '?mode=backup',
]


class SiteFailure(AssertionError):
    pass


def _transient_network(error):
    text = str(error)
    return any(token in text for token in (
        'ERR_NETWORK_CHANGED', 'ERR_TIMED_OUT', 'ERR_CONNECTION',
        'ERR_SOCKET', 'ERR_ABORTED', 'Timeout'))


def goto(page, url):
    last_error = None
    for attempt in range(4):
        try:
            return page.goto(url, wait_until='load', timeout=60_000)
        except PlaywrightError as error:
            last_error = error
            if not _transient_network(error):
                raise
            time.sleep(2 * (attempt + 1))
    raise last_error


def reload_page(page):
    last_error = None
    for attempt in range(4):
        try:
            return page.reload(wait_until='load', timeout=60_000)
        except PlaywrightError as error:
            last_error = error
            if not _transient_network(error):
                raise
            time.sleep(2 * (attempt + 1))
    raise last_error


def route_url(base, route):
    if route.startswith('/?'):
        return base + route[1:]
    if route.startswith('?'):
        return base + route
    if route.startswith('/'):
        return base.rstrip('/') + route
    return base + route


def fetch(url):
    request = urllib.request.Request(
        url, headers={'User-Agent': 'GaborSight-public-demo-check'})
    last_error = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as error:
            if error.code < 500:
                raise SiteFailure(f'HTTP {error.code} for {url}') from error
            last_error = error
        except Exception as error:
            last_error = error
        if attempt < 3:
            time.sleep(1.5 * (attempt + 1))
    raise SiteFailure(f'Request failed for {url}: {last_error}') from last_error


def fetch_text(url):
    status, headers, body = fetch(url)
    assert status == 200, (url, status)
    return headers, body.decode('utf-8')


def start_local_site(root, prefix):
    root = root.resolve()
    prefix = prefix.rstrip('/') + '/'

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            path = urlsplit(self.path).path
            if not path.startswith(prefix):
                self.send_error(404)
                return
            relative = path[len(prefix):] or 'index.html'
            target = (root / relative)
            try:
                target = target.resolve()
                if root not in target.parents and target != root:
                    self.send_error(404)
                    return
                if target.is_dir():
                    if not path.endswith('/'):
                        self.send_response(301)
                        self.send_header('Location', path + '/')
                        self.end_headers()
                        return
                    target = target / 'index.html'
                if not target.is_file():
                    self.send_error(404)
                    return
                data = target.read_bytes()
            except OSError:
                self.send_error(404)
                return
            content_type = mimetypes.guess_type(str(target))[0] or (
                'application/octet-stream')
            if target.suffix == '.js':
                content_type = 'text/javascript'
            elif target.suffix == '.css':
                content_type = 'text/css'
            elif target.suffix == '.html':
                content_type = 'text/html'
            if content_type.startswith('text/'):
                content_type += '; charset=utf-8'
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_port}{prefix}'


@contextlib.contextmanager
def site_url(args):
    if args.site is not None:
        server, url = start_local_site(args.site, args.prefix)
        try:
            yield url, False
        finally:
            server.shutdown()
            server.server_close()
    else:
        if not args.url:
            raise SystemExit('pass a public URL or --site DIR')
        url = args.url if args.url.endswith('/') else args.url + '/'
        yield url, True


class Monitor:
    """Collect console/page/request failures and enforce same-origin GETs."""

    def __init__(self, origin, prefix, with_repro=False):
        self.origin = origin
        self.prefix = prefix
        self.allowed_files = ALLOWED_FILES | (REPRO_FILES if with_repro else set())
        self.errors = []
        self.requests = []
        self.responses = []
        self.history_diag = []

    def attach(self, page, label):
        # Public Pages requests can be slower than a local server; keep the
        # assertions strict while allowing a fresh 3 MB script download.
        page.set_default_timeout(20_000)

        def on_console(msg):
            if msg.type == 'error':
                self.errors.append(f'{label}: console error: {msg.text}')

        def on_page_error(error):
            self.errors.append(f'{label}: pageerror: {error}')

        def on_request_failed(request):
            # A superseded or network-retried document navigation can emit
            # requestfailed while the page still loads; content assertions
            # below prove the document is usable. Resource failures stay fatal.
            if request.is_navigation_request():
                return
            self.errors.append(f'{label}: request failed: {request.url}')

        def on_request(request):
            self.requests.append((request.method, request.url,
                                  request.post_data))
            if request.method not in ('GET', 'HEAD'):
                self.errors.append(
                    f'{label}: non-GET request {request.method} {request.url}')
            if request.post_data:
                self.errors.append(f'{label}: POST data on {request.url}')
            if not request.url.startswith(self.origin + self.prefix):
                self.errors.append(
                    f'{label}: request left the Pages subpath: {request.url}')

        def on_response(response):
            url = response.url
            if not url.startswith(self.origin + self.prefix):
                return
            self.responses.append((response.status, url,
                                   response.headers.get('content-type', '')))
            if response.status >= 400:
                self.errors.append(
                    f'{label}: HTTP {response.status} for {url}')
            path = urlsplit(url).path.lower()
            ctype = response.headers.get('content-type', '').lower()
            if path.endswith('.js') and 'javascript' not in ctype:
                self.errors.append(f'{label}: JS MIME is {ctype} for {url}')
            if path.endswith('.css') and 'text/css' not in ctype:
                self.errors.append(f'{label}: CSS MIME is {ctype} for {url}')
            if path.endswith('.html') and 'text/html' not in ctype:
                self.errors.append(f'{label}: HTML MIME is {ctype} for {url}')
            if path.endswith('.wasm') and ctype.split(';')[0] != 'application/wasm':
                self.errors.append(f'{label}: Wasm MIME is {ctype} for {url}')

        page.on('console', on_console)
        page.on('pageerror', on_page_error)
        page.on('requestfailed', on_request_failed)
        page.on('request', on_request)
        page.on('response', on_response)

    def assert_clean(self):
        assert not self.errors, self.errors
        for method, url, post_data in self.requests:
            assert method == 'GET', (method, url)
            assert not post_data, url
            parts = urlsplit(url)
            relative = parts.path[len(self.prefix):] if parts.path.startswith(
                self.prefix) else None
            if relative is None:
                raise SiteFailure(f'request outside subpath: {url}')
            if relative in ('', 'gallery/', 'repro/'):
                relative += 'index.html'
            assert relative in self.allowed_files, (relative, url)
            query = parts.query.lower()
            for forbidden in ('gabor-sight', 'threshold', 'calibration',
                              'response_ms'):
                assert forbidden not in query, (forbidden, url)


def assert_site_files(base, public, with_repro):
    headers, index = fetch_text(base)
    assert 'text/html' in headers.get('Content-Type', ''), headers
    assert 'GaborSight Lab' in index
    assert 'src="web.js"' in index and 'src="build-info.js"' in index
    assert '_build/' not in index
    assert 'src="/' not in index and 'href="/' not in index
    assert 'sourceMappingURL' not in index
    for asset in ('lab.css', 'history.css', 'home.css', 'ui-tokens.css',
                  'build-info.js', 'version.json',
                  'gallery/index.html', 'gallery/gallery.css',
                  'gallery/gallery.js', 'gallery/assets/manifest.json',
                  'LICENSE', 'THIRD-PARTY.md',
                  'third-party/rabbita-LICENSE.txt',
                  'third-party/science-LICENSE.txt'):
        asset_headers, text = fetch_text(base + asset)
        assert text.strip(), asset
        if asset.endswith('.css'):
            assert 'text/css' in asset_headers.get('Content-Type', ''), asset
    web_headers, web_js = fetch_text(base + 'web.js')
    assert 'javascript' in web_headers.get('Content-Type', ''), web_headers
    assert len(web_js) > 1_000_000
    assert 'sourceMappingURL' not in web_js
    for forbidden in ('C:\\Users\\', 'C:/Users/', '/mnt/c/Users/', '/var/tmp/'):
        assert forbidden not in web_js, forbidden
    _, info_text = fetch_text(base + 'version.json')
    info = json.loads(info_text)
    assert info['app'] == 'GaborSight Lab'
    assert info['lab_version'] == LAB_VERSION, info
    assert info['science_version'] == SCIENCE_VERSION, info
    assert info['science_source'] == 'registry', info
    assert info['science_sha256'] == SCIENCE_SHA, info
    assert info['kind'] == 'github-pages-static', info
    assert info['repository'] == 'https://github.com/pu-007/gaborsight-lab'
    commit = info['commit']
    if public:
        assert re.fullmatch(r'[0-9a-f]{40}', commit), commit
    else:
        assert commit, commit
    _, build_info = fetch_text(base + 'build-info.js')
    assert f'labVersion: "{LAB_VERSION}"' in build_info
    assert f'scienceVersion: "{SCIENCE_VERSION}"' in build_info
    assert f'scienceSha256: "{SCIENCE_SHA}"' in build_info
    assert f'commit: "{commit}"' in build_info
    if with_repro:
        assert 'repro: "./repro/"' in build_info
        assert set(info['repro_sha256']) == REPRO_FILES
        for name in sorted(REPRO_FILES):
            status, headers, body = fetch(base + name)
            assert status == 200 and body, name
            assert hashlib.sha256(body).hexdigest() == info['repro_sha256'][name], name
            if name == 'repro/index.html':
                entry = body.decode('utf-8')
                stamp = re.search(
                    r"""<meta name="lab-commit" content="([^"]+)" data-assets='([^']+)'>""",
                    entry,
                )
                assert stamp and stamp.group(1) == commit, 'Repro entry commit mismatch'
                assets = dict(info['repro_sha256'])
                del assets[name]
                assert json.loads(stamp.group(2)) == assets, 'Repro entry asset mismatch'
            if name.endswith('.wasm'):
                assert headers['Content-Type'].split(';')[0] == 'application/wasm', name
            if name == 'repro/native.json':
                reference = json.loads(body)
                assert reference['scienceVersion'] == SCIENCE_VERSION
                assert reference['scienceSha256'] == SCIENCE_SHA
    return info, index, build_info


def assert_home(page, info, label='home'):
    expect(page.locator('.gs-site-header .gs-brand strong')).to_have_text(
        'GaborSight Lab')
    expect(page.locator('h1')).to_have_text('探索视觉感知')
    expect(page.locator('.gs-hero-copy .gs-lede')).to_contain_text(
        '观察两个时段')
    expect(page.locator('.gs-hero-copy .gs-subtitle')).to_have_count(0)
    expect(page.locator('.gs-hero-note')).to_contain_text('需全屏校准')
    primary = page.get_by_role('link', name='进入单图练习', exact=True)
    expect(primary).to_be_visible()
    assert primary.get_attribute('href') == '?mode=single&session=a'
    expect(page.get_by_role('link', name='选其他模式', exact=True)).to_be_visible()
    expect(page.locator('.gs-preview .field')).to_have_count(2)
    expect(page.locator('#enter')).to_be_visible()
    expect(page.locator('#enter')).to_have_text('试用校准')
    guide = page.locator('.first-visit')
    expect(guide).to_be_visible()
    expect(guide.locator('h2')).to_have_text('第一次使用？')
    expect(guide).to_contain_text('不是医学诊断')
    expect(guide).to_contain_text('记录只保存在当前浏览器本地')
    assert guide.locator('.gs-step').count() == 3
    links = page.locator('.first-visit .gs-guide-links a')
    expect(links).to_have_count(3)
    names = links.all_inner_texts()
    assert names == [
        '查看历史与趋势', '备份与恢复', '使用说明（GitHub）',
    ], names
    footer = page.locator('footer')
    expect(footer).to_contain_text('本应用不提供医学评估。')
    expect(footer).to_contain_text(f'GaborSight Lab {LAB_VERSION}')
    expect(footer).to_contain_text(f'Science {SCIENCE_VERSION}')
    expect(footer).to_contain_text(info['commit'][:7])
    expect(footer).to_contain_text('GitHub 源码')
    expect(footer).to_contain_text('使用说明')
    expect(footer).to_contain_text('第三方许可')
    expect(footer).to_contain_text('静态托管方可能保留服务器访问日志')
    cards = page.locator('.gs-mode-card')
    expect(cards).to_have_count(5)
    assert cards.locator('h3').all_inner_texts() == [
        '单图检测', '三图实验', '清晰图像', '移图实验', '拥挤实验']
    assert page.locator('.gs-mode-card .gs-btn-primary').count() == 5
    expect(page.locator('.gs-site-header .gs-nav-desktop')).to_have_count(1)
    expect(page.locator('.gs-site-header .gs-nav-menu')).to_have_count(1)
    expect(page.locator('.gs-explore a[href="./repro/"]')).to_have_count(
        int('repro_sha256' in info))
    hrefs = set(page.evaluate(
        "() => Array.from(document.querySelectorAll('a[href]'))"
        ".map(a => a.getAttribute('href'))"))
    for required in HOME_ENTRY_HREFS:
        assert required in hrefs, (label, 'missing home entry', required)
    assert page.evaluate('document.activeElement === document.body')
    # Keyboard focus reaches the primary entry with a visible outline.
    for _ in range(40):
        page.keyboard.press('Tab')
        if page.evaluate('document.activeElement.id') == 'enter':
            break
    else:
        raise SiteFailure(f'{label}: #enter not reachable by Tab')
    outline = page.evaluate(
        "getComputedStyle(document.querySelector('#enter')).outlineWidth")
    assert float(outline.replace('px', '')) >= 2, outline


def check_routes(browser, base, monitor, screenshots):
    spec = modes()
    routes = [
        ('?mode=single&session=a', '单图训练'),
        ('?mode=triplet&protocol=contrast&session=a', '三图'),
        ('?mode=triplet&protocol=spacing-full&session=a', '三图'),
        ('?mode=clear&session=a', '清晰图像'),
        ('?mode=clear-full&session=a', '清晰图像'),
        ('?mode=moving&session=a', '移图训练'),
        ('?mode=crowding&session=a', '拥挤训练'),
        ('?mode=crowding-direction&session=a', '拥挤方向识别'),
    ]
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page = context.new_page()
    monitor.attach(page, 'routes')
    try:
        for route, text in routes:
            response = goto(page, base + route)
            assert response is not None and response.status == 200, route
            expect(page.locator('header strong')).to_have_text('GaborSight Lab')
            expect(page.locator('h1')).to_be_visible()
            expect(page.locator('main')).to_contain_text(text)
            expect(page.get_by_role('button', name='全屏校准')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if screenshots:
            goto(page, base + '?mode=triplet&protocol=spacing-full&session=a')
            page.screenshot(path=screenshots / 'route-full-entry-1440x900.png',
                            full_page=True)
    finally:
        context.close()
    return spec


def calibrate_with_validation(page):
    activate(page, '#enter')
    expect(page.locator('#card-width')).to_be_focused()
    page.wait_for_function('document.hasFocus() && !!document.fullscreenElement')
    slider = page.locator('#card-width')
    current = int(slider.input_value())
    for _ in range(abs(401 - current)):
        page.keyboard.press('ArrowRight' if 401 > current else 'ArrowLeft')
    page.keyboard.press('Tab')
    expect(page.locator('#distance')).to_be_focused()
    page.keyboard.type('0')
    expect(page.locator('#hint')).to_contain_text('只填大于零')
    expect(page.locator('#confirm')).to_have_attribute('aria-disabled', 'true')
    page.locator('#distance').fill('500')
    expect(page.locator('#confirm')).to_have_attribute('aria-disabled', 'false')
    page.keyboard.press('Tab')
    expect(page.locator('#confirm')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#result')).to_contain_text('401 缓冲像素，视距 500 mm')


HISTORY_DIAG_INIT_JS = r"""(() => {
  if (window.__gsNavDiag) return;
  const diag = {
    timeOrigin: performance.timeOrigin,
    documentStart: performance.now(),
    domContentLoadedAt: null,
    loadAt: null,
    appMountedAt: null,
    historyRenderedAt: null,
    webJsStart: null,
    webJsEnd: null,
  };
  window.__gsNavDiag = diag;
  const recordApp = () => {
    if (diag.appMountedAt !== null) return;
    const app = document.getElementById('app');
    if (app && app.children && app.children.length > 0) {
      diag.appMountedAt = performance.now();
    }
  };
  const recordHistory = () => {
    if (diag.historyRenderedAt !== null) return;
    if (document.querySelector('.history-page')) {
      diag.historyRenderedAt = performance.now();
    }
  };
  const sample = () => { recordApp(); recordHistory(); };
  const observe = () => {
    sample();
    try {
      const observer = new MutationObserver(sample);
      observer.observe(document.documentElement,
                       {childList: true, subtree: true});
    } catch (error) {}
  };
  if (document.documentElement) observe();
  else document.addEventListener('DOMContentLoaded', observe);
  document.addEventListener('DOMContentLoaded', () => {
    diag.domContentLoadedAt = performance.now();
    sample();
  });
  window.addEventListener('load', () => {
    diag.loadAt = performance.now();
    sample();
  });
  try {
    const observer = new PerformanceObserver(list => {
      for (const entry of list.getEntries()) {
        const clean = (entry.name || '').split('?')[0];
        if (clean.endsWith('/web.js')) {
          diag.webJsStart = entry.startTime;
          diag.webJsEnd = entry.responseEnd;
        }
      }
    });
    observer.observe({type: 'resource', buffered: true});
  } catch (error) {}
})();"""


def _ms(value):
    if isinstance(value, (int, float)):
        return round(float(value), 1)
    return None


def append_history_diag(diag_dir, record):
    if diag_dir is None:
        return
    try:
        diag_dir.mkdir(parents=True, exist_ok=True)
        with (diag_dir / 'history-navigation.jsonl').open(
                'a', encoding='utf-8') as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + '\n')
    except OSError:
        pass


def collect_history_diag(page, click_epoch_ms, monitor):
    try:
        raw = page.evaluate("""() => {
            const diag = window.__gsNavDiag || null;
            const entry = performance.getEntriesByType('navigation')[0];
            const nav = entry ? {
                responseStart: entry.responseStart,
                responseEnd: entry.responseEnd,
                domContentLoadedEventEnd: entry.domContentLoadedEventEnd,
                loadEventEnd: entry.loadEventEnd,
                duration: entry.duration,
            } : null;
            const resources = performance.getEntriesByType('resource')
                .filter(e => (e.name || '').split('?')[0].endsWith('/web.js'))
                .map(e => ({
                    name: (e.name || '').split('/').pop(),
                    startTime: e.startTime,
                    responseEnd: e.responseEnd,
                    duration: e.duration,
                    transferSize: e.transferSize,
                }));
            const app = document.getElementById('app');
            return {
                diag,
                nav,
                resources,
                readyState: document.readyState,
                hasApp: !!app,
                appChildren: app ? app.children.length : 0,
                historyPages: document.querySelectorAll('.history-page').length,
            };
        }""")
    except Exception as error:
        return {'probe_error': str(error)}
    diag = raw.get('diag') or {}
    nav = raw.get('nav') or {}
    resources = raw.get('resources') or []
    web = resources[-1] if resources else {}
    time_origin = diag.get('timeOrigin')
    document_after_click = None
    if isinstance(time_origin, (int, float)):
        document_after_click = round(float(time_origin) - click_epoch_ms, 1)
    app_ready = diag.get('appMountedAt')
    rendered = diag.get('historyRenderedAt')
    web_start = (diag.get('webJsStart')
                 if diag.get('webJsStart') is not None
                 else web.get('startTime'))
    web_end = (diag.get('webJsEnd')
               if diag.get('webJsEnd') is not None
               else web.get('responseEnd'))
    render_after_app = None
    if isinstance(app_ready, (int, float)) and isinstance(rendered, (int, float)):
        render_after_app = rendered - app_ready
    return {
        'document_after_click_ms': document_after_click,
        'dom_content_loaded_ms': _ms(nav.get('domContentLoadedEventEnd')),
        'load_ms': _ms(nav.get('loadEventEnd')),
        'web_js_start_ms': _ms(web_start),
        'web_js_end_ms': _ms(web_end),
        'app_ready_ms': _ms(app_ready),
        'history_render_ms': _ms(rendered),
        'render_after_app_ms': _ms(render_after_app),
        'ready_state': raw.get('readyState'),
        'app_children': raw.get('appChildren'),
        'history_pages': raw.get('historyPages'),
        'resources': resources,
        'requests_tail': [
            [method, urlsplit(url).path]
            for method, url, _ in monitor.requests[-12:]
        ],
        'responses_tail': [
            [code, urlsplit(url).path]
            for code, url, _ in monitor.responses[-16:]
        ],
        'errors_so_far': monitor.errors[-8:],
    }


def click_history_and_wait(page, locator, label, monitor, diag_dir):
    """Click a link that opens the history center and record each phase.

    The content assertion keeps its 5 second budget; we do not raise fixed
    waits to hide slow resources. Load, DOMContentLoaded, web.js response,
    app mount and history render times are recorded for both pass and fail.
    """
    click_started = time.monotonic()
    click_epoch_ms = time.time() * 1000.0
    locator.click()
    click_done = time.monotonic()
    record = {
        'label': label,
        'click_ms': round((click_done - click_started) * 1000.0, 1),
    }
    try:
        expect(page.locator('.history-page')).to_be_visible(timeout=5000)
    except Exception as error:
        record['outcome'] = 'timeout'
        record['total_ms'] = round((time.monotonic() - click_started) * 1000.0, 1)
        record.update(collect_history_diag(page, click_epoch_ms, monitor))
        monitor.history_diag.append(record)
        append_history_diag(diag_dir, record)
        raise SiteFailure(
            f'history navigation did not render within 5s after click '
            f'({label}): {json.dumps(record, ensure_ascii=False)}') from error
    record['outcome'] = 'ok'
    record['total_ms'] = round((time.monotonic() - click_started) * 1000.0, 1)
    record.update(collect_history_diag(page, click_epoch_ms, monitor))
    monitor.history_diag.append(record)
    append_history_diag(diag_dir, record)
    print(
        'history-nav ' + label +
        ': click=' + str(record['click_ms']) +
        'ms load=' + str(record.get('load_ms')) +
        'ms app=' + str(record.get('app_ready_ms')) +
        'ms render=' + str(record.get('history_render_ms')) +
        'ms total=' + str(record['total_ms']) + 'ms', flush=True)


def full_flow(browser, base, info, monitor, shots_dir, temp):
    spec = modes()
    spec_single = spec['single-a']
    spec_full = spec['triplet-control-full']
    stamp = {
        'version': info['science_version'],
        'kind': info['science_source'],
        'sha256': info['science_sha256'],
    }

    def shot(page, name):
        if shots_dir is not None:
            page.screenshot(path=shots_dir / name, full_page=True)

    # Main context: first-visit home, single quick experience, history, full
    # adaptive experiment, downloads, backup export.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    page = context.new_page()
    monitor.attach(page, 'main')
    page.add_init_script(script=HISTORY_DIAG_INIT_JS)
    diag_dir = shots_dir if shots_dir is not None else temp
    try:
        response = goto(page, base)
        assert response is not None and response.status == 200
        assert_home(page, info)
        shot(page, 'home-1440x900.png')
        page.locator('.first-visit details summary').first.click()
        assert page.locator('.first-visit details[open] li').count() == 5
        expect(page.locator('.first-visit')).to_contain_text('快速演示')
        shot(page, 'quick-start-open-1440x900.png')

        # Quick experience through the prominent link, mouse click navigation.
        page.get_by_role('link', name='进入单图练习', exact=True).click()
        expect(page).to_have_url(re.compile(r'mode=single&session=a'))
        expect(page.locator('#trial-session')).to_contain_text('单图训练')
        calibrate_with_validation(page)
        practice(page, spec_single)
        run_session(page, spec_single, RESPONSES_SEVEN, download=False)
        expect(page.locator('#trial-history')).to_be_focused()
        exit_fullscreen_to_history(page)
        expect(page.locator('#session-result')).to_be_focused()
        expect(page.locator('#session-result')).to_contain_text('有效 7 次')
        expect(page.locator('#contrast-sensitivity')).to_be_visible()
        expect(page.locator('#contrast-sensitivity')).to_contain_text(
            '对比敏感度（1/C）')
        expect(page.locator('#contrast-sensitivity')).to_contain_text(
            '由 Michelson 检测阈值换算')
        expect(page.locator('#contrast-sensitivity')).to_contain_text(
            '不表示视力或临床结果')
        shot(page, 'single-result-1440x900.png')
        files = {
            'json': download(page, temp / 'quick', spec_single, 'json'),
            'csv': download(page, temp / 'quick', spec_single, 'csv'),
        }
        verify_download(spec_single, files['json'], files['csv'], stamp=stamp,
                        width=1440, height=900, dpr=1)
        # Refresh restores the finished record and its result.
        reload_page(page)
        expect(page.locator('#trial-session')).to_contain_text('单图训练')
        expect(page.locator('#session-result')).to_contain_text('阈值估计')
        expect(page.locator('#session-result')).to_contain_text('有效 7 次')

        # History center from the header link, refresh and back/forward.
        click_history_and_wait(
            page, page.get_by_role('link', name='历史记录'),
            'main-header-history', monitor, diag_dir)
        expect(page.locator('h1')).to_contain_text('历史中心')
        total = int(page.locator('#history-summary-total').inner_text())
        assert total >= 1, total
        expect(page.locator('.history-page')).to_contain_text('单图训练')
        shot(page, 'history-1440x900.png')
        reload_page(page)
        expect(page.locator('h1')).to_contain_text('历史中心')
        assert int(page.locator('#history-summary-total').inner_text()) >= 1

        # Full adaptive experiment path (triplet unflanked control full).
        response = goto(page, route_url(base, spec_full['url']))
        assert response is not None and response.status == 200
        expect(page.locator('#trial-session')).to_contain_text('三图')
        calibrate(page, dpr=1)
        practice(page, spec_full)
        run_session(page, spec_full, RESPONSES_SEVEN, download=False)
        exit_fullscreen_to_history(page)
        expect(page.locator('#session-result')).to_be_visible()
        expect(page.locator('#contrast-sensitivity')).to_be_visible()
        expect(page.locator('#contrast-sensitivity')).to_contain_text(
            '对比敏感度（1/C）')
        shot(page, 'full-result-1440x900.png')
        files_full = {
            'json': download(page, temp / 'full', spec_full, 'json'),
            'csv': download(page, temp / 'full', spec_full, 'csv'),
        }
        verify_download(spec_full, files_full['json'], files_full['csv'],
                        stamp=stamp, width=1440, height=900, dpr=1)

        # Export a local backup containing both completed sessions.
        goto(page, base + '?mode=backup')
        expect(page.locator('h1')).to_have_text('本地备份与恢复')
        with page.expect_download() as pending:
            page.locator('#backup-download').click()
        backup_path = temp / 'backup.json'
        pending.value.save_as(str(backup_path))
        backup = json.loads(backup_path.read_text())
        assert backup['format'] == 'gabor-sight-backup', backup.get('format')
        assert backup['app_version'] == LAB_VERSION
        assert len(backup['records']) >= 2, len(backup['records'])
        protocols = {record.get('protocol') for record in backup['records']}
        assert spec_single['protocol'] in protocols, protocols
        assert spec_full['protocol'] in protocols, protocols
        shot(page, 'backup-export-1440x900.png')
    finally:
        context.close()

    # Fresh context: read-only backup import and history visibility.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    page = context.new_page()
    monitor.attach(page, 'backup-import')
    try:
        goto(page, base + '?mode=backup')
        expect(page.locator('h1')).to_have_text('本地备份与恢复')
        expect(page.locator('#backup-imported-empty')).to_be_visible()
        with page.expect_file_chooser() as chooser:
            page.locator('#backup-choose').click()
        chooser.value.set_files(str(backup_path))
        expect(page.locator('#backup-summary')).to_contain_text('可导入')
        expect(page.locator('#backup-preview')).to_be_visible()
        page.locator('#backup-confirm').click()
        expect(page.locator('#backup-result-summary')).to_contain_text('已导入')
        expect(page.locator('#backup-result-summary')).to_contain_text('失败 0 条')
        assert page.locator('#backup-imported li').count() >= 2
        shot(page, 'backup-import-result-1440x900.png')
        goto(page, base + '?view=history')
        expect(page.locator('h1')).to_contain_text('历史中心')
        assert int(page.locator('#history-summary-total').inner_text()) >= 2
        expect(page.locator('.history-page')).to_contain_text('导入')
    finally:
        context.close()

    # Configuration page, quick preset, custom edits, validation and save.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1)
    page = context.new_page()
    monitor.attach(page, 'config')
    page.add_init_script(script=HISTORY_DIAG_INIT_JS)
    try:
        goto(page, base)
        page.get_by_role('link', name='实验配置 · 单图检测').click()
        expect(page.locator('h1')).to_contain_text('实验配置 · 单图检测')
        page.locator('#cfg-preset-quick').click()
        expect(page.locator('#config-summary')).to_contain_text('快速演示')
        page.locator('#cfg-frequency_cpd').fill('3.5')
        expect(page.locator('#config-summary')).to_contain_text('自定义实验')
        page.locator('#cfg-start_level').fill('0.95')
        expect(page.locator('#cfg-error-start_level')).to_be_visible()
        expect(page.locator('#config-apply')).to_have_attribute(
            'aria-disabled', 'true')
        shot(page, 'config-error-1440x900.png')
        page.locator('#config-restore').click()
        expect(page.locator('#cfg-start_level')).to_have_value('0.4')
        page.locator('#cfg-preset-quick').click()
        expect(page.locator('#config-summary')).to_contain_text('快速演示')
        page.locator('#config-apply').click()
        expect(page.locator('#config-summary-block')).to_contain_text('快速演示')
        expect(page.locator('#config-summary-block')).to_contain_text(
            '配置快照')
        shot(page, 'config-applied-1440x900.png')

        # Direct deep links and browser refresh/back/forward.
        for route, heading in [
            ('?view=history', '历史中心'),
            ('?mode=backup', '本地备份与恢复'),
            ('?mode=single&configure=1&session=b', '实验配置'),
            ('?mode=triplet&protocol=spacing&session=a', '三图'),
        ]:
            response = goto(page, base + route)
            assert response is not None and response.status == 200, route
            expect(page.locator('h1')).to_contain_text(heading)
            reload_page(page)
            expect(page.locator('h1')).to_contain_text(heading)
        goto(page, base)
        click_history_and_wait(
            page, page.get_by_role('link', name='查看历史与趋势'),
            'config-context-guide-history', monitor, diag_dir)
        page.go_back()
        expect(page.locator('.first-visit')).to_be_visible()
        page.go_forward()
        expect(page.locator('.history-page')).to_be_visible()
    finally:
        context.close()

    # Same-origin tabs: stale tab shows a conflict and cannot overwrite.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1)
    page_a = context.new_page()
    page_b = context.new_page()
    monitor.attach(page_a, 'tab-a')
    monitor.attach(page_b, 'tab-b')
    try:
        spec_b = spec['single-b']
        goto(page_a, route_url(base, spec_b['url']))
        goto(page_b, route_url(base, spec_b['url']))
        expect(page_a.locator('#session-phase-status')).to_have_text(
            '尚未开始 · 请先全屏校准')
        expect(page_b.locator('#session-phase-status')).to_have_text(
            '尚未开始 · 请先全屏校准')
        page_a.bring_to_front()
        calibrate(page_a, dpr=1)
        practice(page_a, spec_b)
        activate(page_a, '#trial-start')
        wait_presentation(page_a, 'single')
        prompt_ready(page_a, 'single')
        _, record = stored(page_a, spec_b['prefix'])
        key = answer_key_for('single', record['trial']['plan'], True)
        page_a.keyboard.press(key)
        wait_stored(page_a, spec_b['prefix'],
                    'trial.accepted_responses === 1', timeout=5000)
        page_b.bring_to_front()
        expect(page_b.locator('#trial-reload')).to_be_visible(timeout=5000)
        expect(page_b.locator('#trial-storage-status')).to_contain_text('冲突')
        expect(page_b.locator('#trial-storage-status')).to_contain_text(
            '重新加载')
        shot(page_b, 'tabs-conflict-1440x900.png')
        with page_b.expect_navigation():
            page_b.locator('#trial-reload').click()
        expect(page_b.locator('#trial-reload')).to_have_count(0)
        wait_stored(page_b, spec_b['prefix'],
                    'trial.accepted_responses === 1', timeout=5000)
        keys = page_a.evaluate('() => Object.keys(localStorage)')
        assert keys and all(key.startswith('gabor-sight:') for key in keys), keys
    finally:
        context.close()

    # A different browser context has isolated storage (no shared identity).
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page = context.new_page()
    monitor.attach(page, 'isolated')
    try:
        goto(page, base + '?mode=single&session=a')
        expect(page.locator('#trial-session')).to_contain_text('单图训练')
        assert page.evaluate('() => Object.keys(localStorage).length') == 0
    finally:
        context.close()


def viewport_checks(browser, base, info, monitor, shots_dir):
    def shot(page, name):
        if shots_dir is not None:
            page.screenshot(path=shots_dir / name, full_page=True)

    configs = [
        ('1920x1080-dpr2', 1920, 1080, 2, 1920, 1080),
        ('390x844', 390, 844, 1, 390, 844),
        ('zoom-200', 720, 450, 2, 1440, 900),
    ]
    for label, width, height, dpr, screen_w, screen_h in configs:
        context = browser.new_context(
            viewport={'width': width, 'height': height},
            screen={'width': screen_w, 'height': screen_h},
            device_scale_factor=dpr)
        page = context.new_page()
        monitor.attach(page, label)
        try:
            response = goto(page, base)
            assert response is not None and response.status == 200
            page.wait_for_function('document.fonts.ready')
            assert page.evaluate(
                'document.documentElement.scrollWidth <= innerWidth'), label
            assert_home(page, info, label=label)
            shot(page, f'home-{label}.png')
            if label == '390x844':
                rects = page.evaluate("""() => Array.from(
                    document.querySelectorAll('.gs-guide-links a, .gs-hero-actions a'))
                    .map(a => { const r = a.getBoundingClientRect();
                        return [r.left, r.right, r.width, r.height]; })""")
                assert all(left >= -1 and right <= width + 1 and w > 1 and h > 1
                           for left, right, w, h in rects), rects
                goto(page, base + '?mode=single&session=a')
                expect(page.locator('#trial-session')).to_contain_text('单图训练')
                assert page.evaluate(
                    'document.documentElement.scrollWidth <= innerWidth')
                shot(page, 'single-entry-390x844.png')
        finally:
            context.close()


def smoke_only(browser, base, info, monitor, shots_dir):
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1)
    page = context.new_page()
    monitor.attach(page, 'smoke')
    try:
        response = goto(page, base)
        assert response is not None and response.status == 200
        page.wait_for_function('document.fonts.ready')
        assert_home(page, info)
        if shots_dir is not None:
            page.screenshot(path=shots_dir / 'smoke-home-1440x900.png',
                            full_page=True)
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url', nargs='?')
    parser.add_argument('--site', type=Path)
    parser.add_argument('--prefix', default='/gaborsight-lab/')
    parser.add_argument('--screenshots', type=Path)
    parser.add_argument('--expect-commit')
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--with-repro', action='store_true')
    args = parser.parse_args()
    shots_dir = args.screenshots
    if shots_dir is not None:
        shots_dir.mkdir(parents=True, exist_ok=True)
    with site_url(args) as (base, public):
        parsed = urlsplit(base)
        monitor = Monitor(f'{parsed.scheme}://{parsed.netloc}', parsed.path)
        info, _, _ = assert_site_files(base, public, args.with_repro)
        if args.expect_commit is not None:
            assert info['commit'] == args.expect_commit, (
                info['commit'], args.expect_commit)
        if shots_dir is not None:
            (shots_dir / 'version.json').write_text(
                json.dumps(info, indent=2) + '\n')
        with headless_browser() as browser:
            if args.smoke:
                smoke_only(browser, base, info, monitor, shots_dir)
                check_routes(browser, base, monitor, shots_dir)
                monitor.assert_clean()
                print('PASS public demo smoke:', base, 'commit=', info['commit'])
                return
            check_routes(browser, base, monitor, shots_dir)
            with tempfile.TemporaryDirectory(prefix='gs-public-') as temp:
                full_flow(browser, base, info, monitor, shots_dir, Path(temp))
            viewport_checks(browser, base, info, monitor, shots_dir)
            monitor.assert_clean()
        print('PASS public demo full:', base, 'commit=', info['commit'],
              'requests=', len(monitor.requests))


if __name__ == '__main__':
    main()
