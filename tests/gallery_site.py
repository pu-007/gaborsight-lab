#!/usr/bin/env python3
"""Static and browser verification for gallery/ under the Pages subpath.

Runs in Linux or WSL with the isolated headless Chromium used by the other Lab
browser tests. It verifies a copy of the built Lab site (or a temporary site built from
the current checkout) and serves it at
/gaborsight-lab/ so every relative path, lazy image, lightbox, experiment
route and the return to Lab are exercised exactly as on GitHub Pages.

Typical use from the Lab repository root:

    moon build
    moonx scripts/build-site.mbtx --output _site --commit local
    CHROMIUM_PATH=/path/to/chrome-headless-shell \
      python3 -B tests/gallery_site.py --site _site \\
        --prefix /gaborsight-lab/ --screenshots /tmp/gs-gallery-shots

If --site is omitted, the script uses ./_site when present or builds a
temporary Lab site with moonx scripts/build-site.mbtx (requires a completed
moon build and .mooncakes).
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import mimetypes
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import xml.etree.ElementTree as ET
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import Error as PlaywrightError

from browser import headless_browser

EXPECTED_GALLERY_PREFIX = "/gaborsight-lab/"

LAB_ROUTES = {
    "../",
    "../?view=history",
    "../?mode=single&session=a",
    "../?mode=single&configure=1&session=a",
    "../?mode=triplet&protocol=contrast-full&session=a",
    "../?mode=triplet&protocol=spacing-full&session=a",
    "../?mode=clear-full&session=a",
    "../?mode=clear&session=a",
    "../?mode=moving&session=a",
    "../?mode=crowding&session=a",
    "../?mode=crowding-direction&session=a",
}

EXPECTED_VISIBLE_IMAGES = 15
EXPECTED_MANIFEST_ASSETS = 17

MIME_OVERRIDES = {
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
    ".png": "image/png",
}


class GalleryFailure(AssertionError):
    pass


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_content_contracts(html: str) -> None:
    section_order = ["gabor", "experiments", "identity", "figures", "explore"]
    positions = []
    for section_id in section_order:
        marker = f'<section id="{section_id}"'
        position = html.find(marker)
        if position < 0:
            raise GalleryFailure(f"missing section {section_id}")
        positions.append(position)
    if positions != sorted(positions):
        raise GalleryFailure(
            "content order must place science before identity covers: "
            + repr(section_order)
        )
    if html.count("<h1") != 1 or 'id="hero-title"' not in html:
        raise GalleryFailure("gallery must have one Chinese hero heading")
    if "h1-en" in html or "开始浏览" in html:
        raise GalleryFailure("duplicate bilingual hero title or old CTA remains")
    if 'href="#gabor">看 Gabor 如何生成' not in html:
        raise GalleryFailure("hero must link directly to #gabor")
    required = [
        "从水平向右逆时针计，条纹与它垂直",
        'transform="rotate(-30 240.5 240.5)"',
        "包络长轴朝右上",
        "三图固定间距，6 cpd",
        "按测试条件等距",
        "对数刻度",
        "水平偏移时参考上下排列",
        "垂直偏移时参考左右排列",
        "向左 / 向下按 ← 或 1，向右 / 向上按 → 或 2",
        "两段各显示一枚 Gabor",
        "进入该有效试次的会话，含本次结束者",
        "17e22c5",
    ]
    for needle in required:
        if needle not in html:
            raise GalleryFailure(f"missing required corrected copy/markup: {needle}")
    forbidden = [
        'transform="rotate(30 240.5 240.5)"',
        "两侧参考固定",
        "1AFC",
        "整体误差随试次下降",
        "整体误差下降",
        "提高估计率与 RMSE",
        "每次呈现一枚清晰、一枚更淡",
        "双对数折线图",
        "双对数纵轴",
        "尚未结束",
        "Hero 使用内联 SVG",
        "全体曲线随次数下降",
    ]
    for needle in forbidden:
        if needle in html:
            raise GalleryFailure(f"stale incorrect copy/markup remains: {needle}")


def check_gallery_tree(repo: Path) -> dict:
    gallery = repo / "gallery"
    index = gallery / "index.html"
    if not index.is_file():
        raise GalleryFailure("gallery/index.html is missing")
    manifest_path = gallery / "assets" / "manifest.json"
    if not manifest_path.is_file():
        raise GalleryFailure("gallery/assets/manifest.json is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != "gaborsight-visual-gallery-assets-v1":
        raise GalleryFailure(f"unexpected manifest schema: {manifest.get('schema')}")
    commits = manifest.get("fixed_commits", {})
    # Pages CI has only Lab. Compare the generator pins without requiring
    # Pillow or the Workspace and Science Git histories for a full rebuild.
    generator = runpy.run_path(str(repo_root() / "scripts/gallery-assets.py"))
    for project in ("workspace", "science", "lab"):
        default = generator[f"DEFAULT_{project.upper()}_COMMIT"]
        if commits.get(f"pu-007/gaborsight-{project}") != default:
            raise GalleryFailure(f"{project} generator default differs from manifest")
    for name, commit in commits.items():
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise GalleryFailure(f"invalid fixed commit for {name}: {commit}")
    html = index.read_text(encoding="utf-8")
    assets = manifest.get("assets", [])
    if not assets:
        raise GalleryFailure("manifest has no assets")
    if len(assets) != EXPECTED_MANIFEST_ASSETS:
        raise GalleryFailure(
            f"expected {EXPECTED_MANIFEST_ASSETS} manifest assets, found {len(assets)}"
        )
    check_content_contracts(html)
    listed: set[str] = set()
    for entry in assets:
        relative = entry["path"]
        if relative in listed:
            raise GalleryFailure(f"duplicate manifest path: {relative}")
        listed.add(relative)
        path = gallery / "assets" / relative
        if not path.is_file():
            raise GalleryFailure(f"missing gallery asset: {relative}")
        data_bytes = path.read_bytes()
        if len(data_bytes) != entry["bytes"]:
            raise GalleryFailure(
                f"size mismatch for {relative}: {len(data_bytes)} != {entry['bytes']}"
            )
        if hashlib.sha256(data_bytes).hexdigest() != entry["sha256"]:
            raise GalleryFailure(f"sha256 mismatch for {relative}")
        if f"assets/{relative}" not in html:
            raise GalleryFailure(f"asset not referenced by index.html: {relative}")
        source = entry.get("source", {})
        commit = commits.get(source.get("repository"))
        if not commit or source.get("commit") != commit:
            raise GalleryFailure(f"asset source does not match its repository: {relative}")
        if relative == "figures/staircase-robustness.svg":
            figure = html.partition('id="fig-robust-title"')[2].partition("</article>")[0]
            tutorial = (
                f"https://github.com/pu-007/gaborsight-science/blob/{commit}/"
                "docs/tutorials/staircase-reliability.md"
            )
            expected_links = {
                "原始文档": tutorial,
                "复现入口": f"{tutorial}#limits-version-notes-and-references",
                "原始 SVG": f"assets/{relative}",
            }
            for label, href in expected_links.items():
                link = rf'<a\b[^>]*\shref="{re.escape(href)}"[^>]*>\s*{label}\s*<'
                if not re.search(link, figure):
                    raise GalleryFailure(f"FIG.04 {label} must link to {href}")
    actual = {
        path.relative_to(gallery / "assets").as_posix()
        for path in (gallery / "assets").rglob("*")
        if path.is_file() and path.name != "manifest.json"
    }
    if actual != listed:
        raise GalleryFailure(
            f"gallery/assets contains unlisted files: {sorted(actual ^ listed)}"
        )
    # Static safety and accessibility invariances.
    for name in ("index.html", "gallery.css", "gallery.js"):
        text = (gallery / name).read_text(encoding="utf-8")
        for forbidden in (
            "C:\\Users\\",
            "C:/Users/",
            "/mnt/c/Users/",
            "/var/tmp/",
            "file:///",
            "_build/",
        ):
            if forbidden in text:
                raise GalleryFailure(f"{name} contains forbidden local reference {forbidden}")
    if re.search(r'(?:src|href)="/[^/]', html):
        raise GalleryFailure("index.html contains a root-absolute src or href")
    if re.search(r"<script[^>]+src=[\"']https?://", html):
        raise GalleryFailure("index.html loads an external script")
    if re.search(r"<link[^>]+rel=[\"']stylesheet[\"'][^>]+href=[\"']https?://", html):
        raise GalleryFailure("index.html loads an external stylesheet")
    if re.search(r"<img[^>]+src=[\"']https?://", html):
        raise GalleryFailure("index.html loads an external image")
    for tag in re.findall(r"<img\b[^>]*>", html):
        if 'id="lightbox-image"' in tag:
            if 'alt="' not in tag:
                raise GalleryFailure("lightbox image has no alt text")
            continue
        if 'alt="' not in tag or 'alt=""' in tag:
            raise GalleryFailure(f"image without meaningful alt: {tag[:100]}")
        if 'width="' not in tag or 'height="' not in tag:
            raise GalleryFailure(f"image without intrinsic dimensions: {tag[:100]}")
        if 'loading="lazy"' not in tag:
            raise GalleryFailure(f"image is not lazy-loaded: {tag[:100]}")
    for match in re.finditer(r'<a\b[^>]*target="_blank"[^>]*>', html):
        tag = match.group(0)
        if "rel=\"noopener" not in tag:
            raise GalleryFailure(f"target=_blank link without noopener: {tag[:120]}")
    return manifest


@contextlib.contextmanager
def staged_site(args: argparse.Namespace, repo: Path):
    with tempfile.TemporaryDirectory(prefix="gs-gallery-site-") as temp:
        temp_path = Path(temp)
        site = temp_path / "site"
        source = Path(args.site).resolve() if args.site else repo / "_site"
        if source.is_dir() and (source / "index.html").is_file() and (
            source / "web.js"
        ).is_file():
            shutil.copytree(source, site)
        elif args.site:
            raise GalleryFailure("The requested site must contain index.html and web.js")
        else:
            built = repo / "_build/js/debug/build/cmd/web/web.js"
            if not built.is_file():
                raise GalleryFailure(
                    "No built Lab site found. Run moon build and "
                    "moonx scripts/build-site.mbtx --output _site --commit local, "
                    "or pass --site DIR."
                )
            site.mkdir(parents=True)
            result = subprocess.run(
                [
                    "moonx",
                    "scripts/build-site.mbtx",
                    "--output",
                    str(site),
                    "--commit",
                    "local",
                ],
                cwd=repo,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            if result.returncode != 0:
                raise GalleryFailure(
                    "build-site.mbtx failed while staging the gallery test:\n"
                    + result.stdout[-2000:]
                )
        # Exercise the actual build, including the links and assets users receive.
        check_gallery_tree(site)
        check_staircase_robustness_svg(site / "gallery")
        yield site


def start_local_site(root: Path, prefix: str):
    root = root.resolve()
    prefix = "/" + prefix.strip("/") + "/"

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_HEAD(self):
            self._serve(send_body=False)

        def do_GET(self):
            self._serve(send_body=True)

        def _serve(self, *, send_body: bool):
            path = urlsplit(self.path).path
            if not path.startswith(prefix):
                self.send_error(404)
                return
            relative = path[len(prefix):] or "index.html"
            target = (root / relative).resolve()
            if root not in target.parents and target != root:
                self.send_error(404)
                return
            if target.is_dir():
                target = target / "index.html"
            if not target.is_file():
                self.send_error(404)
                return
            try:
                data = target.read_bytes()
            except OSError:
                self.send_error(404)
                return
            content_type = MIME_OVERRIDES.get(target.suffix.lower())
            if content_type is None:
                content_type = mimetypes.guess_type(str(target))[0] or (
                    "application/octet-stream"
                )
                if content_type.startswith("text/"):
                    content_type += "; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if send_body:
                self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}{prefix}"


class Monitor:
    def __init__(self, origin: str, scope_prefix: str, label: str):
        self.origin = origin
        self.scope_prefix = scope_prefix
        self.label = label
        self.errors: list[str] = []
        self.requests: list[tuple[str, str]] = []
        self.responses: list[tuple[int, str, str]] = []

    def attach(self, page):
        page.set_default_timeout(20_000)

        def on_console(msg):
            if msg.type == "error":
                self.errors.append(f"{self.label}: console error: {msg.text}")

        def on_page_error(error):
            self.errors.append(f"{self.label}: pageerror: {error}")

        def on_request_failed(request):
            if request.is_navigation_request():
                return
            self.errors.append(f"{self.label}: request failed: {request.url}")

        def on_request(request):
            self.requests.append((request.method, request.url))
            if request.method not in ("GET", "HEAD"):
                self.errors.append(
                    f"{self.label}: non-GET request {request.method} {request.url}"
                )
            if request.post_data:
                self.errors.append(f"{self.label}: POST data on {request.url}")
            if not request.url.startswith(self.scope_prefix):
                self.errors.append(
                    f"{self.label}: request left scope {self.scope_prefix}: {request.url}"
                )

        def on_response(response):
            url = response.url
            self.responses.append(
                (
                    response.status,
                    url,
                    response.headers.get("content-type", ""),
                )
            )
            if response.status >= 400:
                self.errors.append(f"{self.label}: HTTP {response.status} for {url}")
            path = urlsplit(url).path.lower()
            ctype = response.headers.get("content-type", "").lower()
            checks = [
                (path.endswith(".js"), "javascript", "JS"),
                (path.endswith(".css"), "text/css", "CSS"),
                (path.endswith(".html") or path.endswith("/"), "text/html", "HTML"),
                (path.endswith(".svg"), "image/svg+xml", "SVG"),
                (path.endswith(".webp"), "image/webp", "WebP"),
                (path.endswith(".png"), "image/png", "PNG"),
                (path.endswith(".json"), "application/json", "JSON"),
            ]
            for matches, expected, name in checks:
                if matches and expected not in ctype:
                    self.errors.append(
                        f"{self.label}: {name} MIME is {ctype!r} for {url}"
                    )

        page.on("console", on_console)
        page.on("pageerror", on_page_error)
        page.on("requestfailed", on_request_failed)
        page.on("request", on_request)
        page.on("response", on_response)

    def assert_clean(self):
        if self.errors:
            raise GalleryFailure("\n".join(self.errors))


def load_gallery(page, url: str, monitor: Monitor):
    response = page.goto(url, wait_until="load", timeout=60_000)
    if response is None or response.status != 200:
        raise GalleryFailure(f"gallery document did not return 200: {response}")
    page.wait_for_function("document.readyState === 'complete'")
    page.evaluate("() => document.fonts.ready.then(() => true)")
    # Disable smooth scrolling only for deterministic test scrolling/screenshots.
    page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; }")
    page.evaluate(
        """async () => {
          const imgs = Array.from(document.images).filter(i => i.getAttribute('src'));
          for (const img of imgs) {
            if (img.getClientRects().length === 0) continue;
            img.loading = 'eager';
            img.scrollIntoView({ block: 'center' });
            await new Promise(r => setTimeout(r, 120));
            for (let i = 0; i < 50 && !(img.complete && img.naturalWidth > 0); i++) {
              await new Promise(r => setTimeout(r, 80));
            }
          }
          scrollTo(0, 0);
          await new Promise(r => setTimeout(r, 250));
        }"""
    )
    images = page.evaluate(
        """() => Array.from(document.images)
          .filter(i => i.getAttribute('src') && i.getClientRects().length > 0)
          .map(i => ({
            src: i.getAttribute('src'),
            complete: i.complete,
            width: i.naturalWidth,
            height: i.naturalHeight,
            alt: i.alt,
            declaredWidth: i.getAttribute('width'),
            declaredHeight: i.getAttribute('height'),
          }))"""
    )
    if len(images) < EXPECTED_VISIBLE_IMAGES:
        raise GalleryFailure(
            f"expected {EXPECTED_VISIBLE_IMAGES} visible images, found {len(images)}"
        )
    bad = [
        image
        for image in images
        if not image["complete"]
        or image["width"] <= 0
        or image["height"] <= 0
        or not image["alt"]
    ]
    if bad:
        monitor.assert_clean()
        raise GalleryFailure(f"images failed to load or lack alt: {bad}")
    for image in images:
        if image["declaredWidth"] and image["declaredHeight"]:
            declared = int(image["declaredWidth"]) / int(image["declaredHeight"])
            actual = image["width"] / image["height"]
            if abs(declared - actual) > 0.02:
                raise GalleryFailure(
                    f"image aspect ratio differs from declared size: {image['src']}"
                )
    page.wait_for_timeout(150)
    return images


def layout_metrics(page):
    return page.evaluate(
        """() => {
          const clipped = [];
          const selectors = [
            'main h1', 'main h2', 'main h3', 'main p', 'main dt', 'main dd',
            'main figcaption', 'main .button', 'main .plate-tabs label',
            'main .explore-card', 'footer p', 'footer a', '.site-header a',
            '.site-header button'
          ];
          for (const el of document.querySelectorAll(selectors.join(','))) {
            if (el.closest('.site-nav')) continue;
            const rect = el.getBoundingClientRect();
            const style = getComputedStyle(el);
            if (rect.width <= 1 || rect.height <= 1) continue;
            if (style.display === 'none' || style.visibility === 'hidden') continue;
            if (rect.right > innerWidth + 1 || rect.left < -1) {
              clipped.push({
                tag: el.tagName,
                cls: typeof el.className === 'string' ? el.className : '',
                text: (el.textContent || '').trim().slice(0, 48),
                left: Math.round(rect.left),
                right: Math.round(rect.right),
              });
            }
          }
          const smallTargets = [];
          for (const el of document.querySelectorAll(
              '.site-header a, .site-header button, main .button, main .figure-button, main .plate-tabs label, main .explore-card'
          )) {
            const rect = el.getBoundingClientRect();
            const style = getComputedStyle(el);
            if (rect.width <= 1 || rect.height <= 1) continue;
            if (style.display === 'none' || style.visibility === 'hidden') continue;
            if (rect.height < 40 || rect.width < 24) {
              smallTargets.push({
                tag: el.tagName,
                cls: typeof el.className === 'string' ? el.className : '',
                text: (el.textContent || '').trim().slice(0, 36),
                width: Math.round(rect.width),
                height: Math.round(rect.height),
              });
            }
          }
          return {
            viewport: [innerWidth, innerHeight],
            dpr: devicePixelRatio,
            scroll: [document.documentElement.scrollWidth, document.documentElement.scrollHeight],
            overflow: document.documentElement.scrollWidth - innerWidth,
            clipped,
            smallTargets,
            bodyBackground: getComputedStyle(document.body).backgroundColor,
            bodyColor: getComputedStyle(document.body).color,
            reducedMotion: document.documentElement.dataset.motion || '',
          };
        }"""
    )


def assert_layout(metrics, label: str):
    if metrics["overflow"] > 1:
        raise GalleryFailure(
            f"{label}: horizontal overflow {metrics['overflow']} at {metrics['viewport']}"
        )
    if metrics["clipped"]:
        raise GalleryFailure(f"{label}: clipped text/controls: {metrics['clipped']}")
    if metrics["smallTargets"]:
        raise GalleryFailure(
            f"{label}: touch targets below 40px: {metrics['smallTargets']}"
        )


def jump(page, selector: str, offset: int = 76):
    page.evaluate(
        """([selector, offset]) => {
          const el = document.querySelector(selector);
          if (!el) return;
          const y = el.getBoundingClientRect().top + scrollY - offset;
          scrollTo(0, Math.max(0, y));
        }""",
        [selector, offset],
    )
    page.wait_for_timeout(180)


def shot(page, destination: Path | None, name: str, *, full_page: bool = False):
    if destination is None:
        return
    destination.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(destination / f"{name}.png"), full_page=full_page)


def check_gallery_interactions(page, gallery_url: str):
    # Gabor plate switcher is a native radio group (keyboard arrows work).
    page.locator("#plate-a").focus()
    page.keyboard.press("ArrowRight")
    page.wait_for_function("document.getElementById('plate-b').checked")
    page.wait_for_function(
        "(() => { const img = document.querySelector('.plate-b img');"
        " return img && img.complete && img.naturalWidth > 0; })()",
        timeout=10_000,
    )
    visible = page.evaluate(
        """() => ({
          a: getComputedStyle(document.querySelector('.plate-a')).display,
          b: getComputedStyle(document.querySelector('.plate-b')).display,
          c: getComputedStyle(document.querySelector('.plate-c')).display,
        })"""
    )
    if not (visible["a"] == "none" and visible["b"] != "none" and visible["c"] == "none"):
        raise GalleryFailure(f"Gabor plate B did not become the visible panel: {visible}")
    page.keyboard.press("ArrowRight")
    page.wait_for_function("document.getElementById('plate-c').checked")
    page.wait_for_function(
        "(() => { const img = document.querySelector('.plate-c img');"
        " return img && img.complete && img.naturalWidth > 0; })()",
        timeout=10_000,
    )
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowLeft")
    page.wait_for_function("document.getElementById('plate-a').checked")

    # Motion toggle initializes from storage/media query and persists locally.
    if page.evaluate("document.documentElement.dataset.motion") != "full":
        raise GalleryFailure("motion state did not default to full in a light context")
    toggle = page.locator("#motion-toggle")
    if toggle.get_attribute("aria-pressed") != "false":
        raise GalleryFailure("motion toggle should start with aria-pressed=false")
    toggle.click()
    if page.evaluate("document.documentElement.dataset.motion") != "reduced":
        raise GalleryFailure("motion toggle did not switch to reduced")
    if toggle.get_attribute("aria-pressed") != "true":
        raise GalleryFailure("motion toggle did not update aria-pressed")
    page.reload(wait_until="load")
    page.evaluate("() => document.fonts.ready.then(() => true)")
    if page.evaluate("document.documentElement.dataset.motion") != "reduced":
        raise GalleryFailure("reduced motion choice did not persist after reload")
    page.locator("#motion-toggle").click()
    if page.evaluate("document.documentElement.dataset.motion") != "full":
        raise GalleryFailure("motion toggle did not restore full motion")
    # Reset stored preference before the remaining flow.
    page.evaluate("() => { try { localStorage.removeItem('gabor-sight-gallery:motion'); } catch (_) {} }")

    # Lightbox: open from keyboard, navigate within group, trap focus, restore.
    trigger = page.locator('[data-lightbox][data-group="identity"]').first
    trigger.focus()
    page.keyboard.press("Enter")
    page.wait_for_function("document.getElementById('lightbox').open")
    if page.locator("#lightbox-counter").inner_text().strip() != "1 / 3":
        raise GalleryFailure("identity lightbox counter should start at 1 / 3")
    if not page.locator("#lightbox-image").get_attribute("src").endswith(
        "assets/branding/gaborsight-science.png"
    ):
        raise GalleryFailure("identity lightbox opened the wrong image")
    if page.evaluate("document.activeElement && document.activeElement.id") != "lightbox-close":
        raise GalleryFailure("lightbox did not move focus to its close button")
    page.keyboard.press("ArrowRight")
    if page.locator("#lightbox-counter").inner_text().strip() != "2 / 3":
        raise GalleryFailure("lightbox ArrowRight did not advance within group")
    if not page.locator("#lightbox-image").get_attribute("src").endswith(
        "assets/branding/gaborsight-lab.png"
    ):
        raise GalleryFailure("lightbox ArrowRight loaded the wrong image")
    page.keyboard.press("ArrowLeft")
    if page.locator("#lightbox-counter").inner_text().strip() != "1 / 3":
        raise GalleryFailure("lightbox ArrowLeft did not return to first image")
    for _ in range(10):
        page.keyboard.press("Tab")
        inside = page.evaluate(
            "document.activeElement && document.getElementById('lightbox').contains(document.activeElement)"
        )
        if not inside:
            raise GalleryFailure("focus escaped the open lightbox dialog")
    page.keyboard.press("Escape")
    page.wait_for_function("!document.getElementById('lightbox').open")
    restored = page.evaluate(
        "document.activeElement && document.activeElement === document.querySelector('[data-lightbox][data-group=\"identity\"]')"
    )
    if not restored:
        raise GalleryFailure("lightbox did not restore focus to its trigger after Escape")
    if page.evaluate("document.documentElement.classList.contains('lightbox-open')"):
        raise GalleryFailure("lightbox did not remove the scroll-lock class")

    figure_trigger = page.locator('[data-lightbox][data-group="figures"]').first
    figure_trigger.click()
    page.wait_for_function("document.getElementById('lightbox').open")
    if not page.locator("#lightbox-image").get_attribute("src").endswith(
        "assets/figures/weibull-curves.svg"
    ):
        raise GalleryFailure("figure lightbox opened the wrong SVG")
    if page.locator("#lightbox-counter").inner_text().strip() != "1 / 6":
        raise GalleryFailure("figure lightbox counter should start at 1 / 6")
    if not page.locator("#lightbox-original").get_attribute("href").endswith(
        "assets/figures/weibull-curves.svg"
    ):
        raise GalleryFailure("figure lightbox original link is wrong")
    page.locator("#lightbox-close").click()
    page.wait_for_function("!document.getElementById('lightbox').open")
    if not page.evaluate(
        "document.activeElement && document.activeElement === document.querySelector('[data-lightbox][data-group=\"figures\"]')"
    ):
        raise GalleryFailure("lightbox close button did not restore focus")

    # Reduced-motion media query is honoured on first load.
    context = page.context
    reduced = context.browser.new_context(
        viewport={"width": 1440, "height": 900},
        color_scheme="light",
        reduced_motion="reduce",
    )
    try:
        reduced_page = reduced.new_page()
        reduced_page.goto(gallery_url, wait_until="load")
        if reduced_page.evaluate("document.documentElement.dataset.motion") != "reduced":
            raise GalleryFailure("prefers-reduced-motion was not applied on load")
        if reduced_page.locator("#motion-toggle").get_attribute("aria-pressed") != "true":
            raise GalleryFailure("prefers-reduced-motion did not update the toggle")
    finally:
        reduced.close()

    # Anchor links use section ids that exist.
    missing_fragments = page.evaluate(
        """() => Array.from(document.querySelectorAll('a[href^="#"]'))
          .map(a => a.getAttribute('href').slice(1))
          .filter(id => id && !document.getElementById(id))"""
    )
    if missing_fragments:
        raise GalleryFailure(f"anchor targets missing: {missing_fragments}")


def check_links(page, gallery_url: str, origin: str, prefix: str, with_repro: bool):
    links = page.evaluate(
        """() => Array.from(document.querySelectorAll('a[href]')).map(a => ({
          href: a.getAttribute('href'),
          target: a.getAttribute('target') || '',
          rel: a.getAttribute('rel') || '',
          text: (a.textContent || '').trim().slice(0, 60),
        }))"""
    )
    lab_links = set()
    for link in links:
        href = link["href"]
        if not href or href.startswith("#"):
            continue
        if href.startswith("../"):
            lab_links.add(href)
            continue
        if href.startswith("/"):
            raise GalleryFailure(f"root-absolute href in gallery: {href}")
        if href.startswith(("http://", "https://")):
            if href.startswith("http://"):
                raise GalleryFailure(f"non-HTTPS external link: {href}")
            if link["target"] == "_blank" and "noopener" not in link["rel"]:
                raise GalleryFailure(f"external link without noopener: {href}")
            continue
        if link["target"] == "_blank" and "noopener" not in link["rel"]:
            raise GalleryFailure(f"local _blank link without noopener: {href}")
    expected = LAB_ROUTES | ({"../repro/"} if with_repro else set())
    missing = expected - lab_links
    unexpected = lab_links - expected
    if missing:
        raise GalleryFailure(f"expected Lab links missing from gallery: {sorted(missing)}")
    if unexpected:
        raise GalleryFailure(f"unexpected relative links in gallery: {sorted(unexpected)}")

    # Each Lab route resolves under the Pages subpath and serves the Lab entry.
    for href in sorted(LAB_ROUTES):
        resolved = urljoin(gallery_url, href)
        parts = urlsplit(resolved)
        if not resolved.startswith(origin + prefix):
            raise GalleryFailure(f"Lab link leaves the Pages subpath: {href} -> {resolved}")
        request = page.context.request.get(resolved)
        if request.status != 200:
            raise GalleryFailure(f"Lab route returned HTTP {request.status}: {resolved}")
        content_type = request.headers.get("content-type", "")
        if "text/html" not in content_type:
            raise GalleryFailure(f"Lab route MIME is {content_type!r}: {resolved}")
        html = request.text()
        if 'id="app"' not in html or "web.js" not in html or "GaborSight Lab" not in html:
            raise GalleryFailure(f"Lab route did not serve the Lab entry: {resolved}")


def browse_lab_routes(browser, origin: str, prefix: str, gallery_url: str):
    lab_base = origin + prefix
    context = browser.new_context(
        viewport={"width": 1440, "height": 900},
        color_scheme="light",
    )
    try:
        page = context.new_page()
        lab_monitor = Monitor(origin, lab_base, "lab")
        lab_monitor.attach(page)
        # Return to Lab by clicking the gallery header link.
        page.goto(gallery_url, wait_until="load")
        page.evaluate("() => { document.documentElement.style.scrollBehavior = 'auto'; }")
        page.locator(".lab-link").first.click()
        page.wait_for_function(
            "(path) => location.pathname === path", arg=prefix, timeout=20_000
        )
        page.wait_for_function(
            "document.querySelector('#app') && document.querySelector('#app').innerText.includes('GaborSight Lab')",
            timeout=30_000,
        )
        page.go_back(wait_until="load")
        if "视觉科学画廊" not in page.title():
            raise GalleryFailure("browser Back did not return to the gallery")

        # Check every distinct experiment route actually renders in the Lab app.
        routes = sorted(
            route
            for route in LAB_ROUTES
            if "mode=" in route and route != "../?mode=single&configure=1&session=a"
        )
        for route in routes:
            resolved = urljoin(gallery_url, route)
            response = page.goto(resolved, wait_until="domcontentloaded", timeout=30_000)
            if response is None or response.status != 200:
                raise GalleryFailure(f"Lab route failed to load: {resolved}")
            page.wait_for_function(
                "document.querySelector('#app') && document.querySelector('#app').children.length > 0",
                timeout=30_000,
            )
            page.wait_for_timeout(150)
            text = page.locator("body").inner_text(timeout=10_000)
            if "GaborSight Lab" not in text or len(text.strip()) < 20:
                raise GalleryFailure(f"Lab route rendered no usable UI: {resolved}")
            if len(urlsplit(page.url).query) == 0:
                raise GalleryFailure(f"Lab route lost its query string: {resolved}")
        # History route is also a real Lab page.
        history = urljoin(gallery_url, "../?view=history")
        response = page.goto(history, wait_until="domcontentloaded", timeout=30_000)
        if response is None or response.status != 200:
            raise GalleryFailure("Lab history route did not load")
        page.wait_for_function(
            "document.querySelector('#app') && document.querySelector('#app').children.length > 0",
            timeout=30_000,
        )
        page.wait_for_timeout(150)
        if "历史" not in page.locator("body").inner_text(timeout=10_000):
            raise GalleryFailure("Lab history route did not render history UI")
        lab_monitor.assert_clean()
        return {
            "requests": len(lab_monitor.requests),
            "responses": len(lab_monitor.responses),
            "routes": routes,
        }
    finally:
        context.close()


def capture_viewport(browser, gallery_url, name, *, viewport, dpr, scheme, monitor_factory, screenshots):
    context = browser.new_context(
        viewport=viewport,
        device_scale_factor=dpr,
        color_scheme=scheme,
        is_mobile=viewport["width"] <= 480,
        has_touch=viewport["width"] <= 480,
    )
    try:
        page = context.new_page()
        monitor = monitor_factory(name)
        monitor.attach(page)
        images = load_gallery(page, gallery_url, monitor)
        metrics = layout_metrics(page)
        assert_layout(metrics, name)
        if scheme == "dark":
            if metrics["bodyBackground"] in ("rgb(243, 240, 231)", "rgba(0, 0, 0, 0)", ""):
                raise GalleryFailure(f"{name}: dark theme background not applied")
        if dpr == 1:
            shot(page, screenshots, f"{name}-full", full_page=True)
        page.evaluate("() => { scrollTo(0, 0); }")
        page.wait_for_timeout(120)
        shot(page, screenshots, f"{name}-hero")
        jump(page, "#gabor")
        shot(page, screenshots, f"{name}-gabor")
        page.locator('label[for="plate-c"]').click()
        page.wait_for_function(
            """() => {
              const img = document.querySelector('.plate-c img');
              return img && img.complete && img.naturalWidth === 481;
            }"""
        )
        page.wait_for_timeout(220)
        shot(page, screenshots, f"{name}-gabor-30deg")
        page.locator('label[for="plate-a"]').click()
        page.wait_for_function(
            """() => {
              const img = document.querySelector('.plate-a img');
              return img && img.complete && img.naturalWidth === 481;
            }"""
        )
        jump(page, "#experiments")
        shot(page, screenshots, f"{name}-experiments")
        jump(page, "#identity")
        shot(page, screenshots, f"{name}-identity")
        jump(page, "#figures")
        shot(page, screenshots, f"{name}-figures")
        monitor.assert_clean()
        return {
            "metrics": metrics,
            "requests": len(monitor.requests),
            "responses": len(monitor.responses),
            "images": len(images),
        }
    finally:
        context.close()


def check_content_in_dom(page):
    alpha = page.evaluate(
        """() => Array.from(document.querySelectorAll('main > section')).map(s => s.id || 'hero')"""
    )
    if alpha[:4] != ["hero", "gabor", "experiments", "identity"]:
        raise GalleryFailure(f"science content must lead the page: {alpha}")
    hero_cta = page.locator(".hero-actions .button.primary")
    if " ".join(hero_cta.inner_text().split()) != "看 Gabor 如何生成 ↓":
        raise GalleryFailure(f"unexpected hero CTA text: {hero_cta.inner_text()!r}")
    if hero_cta.get_attribute("href") != "#gabor":
        raise GalleryFailure("hero CTA does not target #gabor")
    title = page.locator("#hero-title")
    if title.count() != 1 or title.inner_text().strip() != "视觉科学画廊":
        raise GalleryFailure("hero title must be the single Chinese heading")

    robust = page.locator("article[aria-labelledby='fig-robust-title']")
    robust_text = robust.inner_text()
    for needle in [
        "79%", "95.5%", "99.5%", "0.0667", "0.0623", "0.0420",
        "100%", "199/200", "四舍五入",
        "进入该有效试次的会话，含本次结束者", "n=108/76", "曲线有波动",
    ]:
        if needle not in robust_text:
            raise GalleryFailure(f"FIG.04 body missing {needle!r}")
    for bad in ["整体误差", "提高估计率与 RMSE", "尚未结束", "全体曲线随次数下降"]:
        if bad in robust_text:
            raise GalleryFailure(f"FIG.04 body still claims {bad!r}")
    robust_trigger = page.locator(
        '[data-lightbox][data-group="figures"]'
    ).nth(3)
    robust_data = robust_trigger.evaluate(
        """el => ({
          desc: el.dataset.desc || '',
          alt: el.dataset.alt || '',
          imgAlt: el.querySelector('img') ? el.querySelector('img').alt : '',
        })"""
    )
    for key in ("desc", "alt", "imgAlt"):
        text = robust_data[key]
        rate_needles = (
            ["79%", "95.5%", "99.5%", "100%", "199/200", "四舍五入"]
            if key == "desc"
            else ["79.0%", "95.5%", "99.5%", "158/200", "199/200"]
        )
        for needle in rate_needles + [
            "0.0667", "0.0623", "0.0420",
            "进入该有效试次的会话，含本次结束者",
        ]:
            if needle not in text:
                raise GalleryFailure(f"FIG.04 {key} missing {needle!r}")
        for bad in ["整体误差", "提高估计率与 RMSE", "尚未结束", "全体曲线随次数下降"]:
            if bad in text:
                raise GalleryFailure(f"FIG.04 {key} still claims {bad!r}")

    bench_text = page.locator(
        "article[aria-labelledby='fig-bench-title']"
    ).inner_text()
    for needle in ["按测试条件等距", "对数刻度", "微秒", "只有耗时纵轴取对数"]:
        if needle not in bench_text:
            raise GalleryFailure(f"FIG.06 body missing {needle!r}")
    if "双对数" in bench_text:
        raise GalleryFailure("FIG.06 must not describe both axes as logarithmic")
    bench_data = page.locator(
        '[data-lightbox][data-group="figures"]'
    ).nth(5).evaluate(
        """el => ({
          desc: el.dataset.desc || '',
          alt: el.dataset.alt || '',
          imgAlt: el.querySelector('img') ? el.querySelector('img').alt : '',
        })"""
    )
    for key in ("desc", "alt", "imgAlt"):
        text = bench_data[key]
        for needle in ["按测试条件等距", "对数刻度", "微秒"]:
            if needle not in text:
                raise GalleryFailure(f"FIG.06 {key} missing {needle!r}")
        if "双对数" in text:
            raise GalleryFailure(f"FIG.06 {key} must not say dual-log axes")

    moving_text = page.locator(
        "article[aria-labelledby='exp-moving-title']"
    ).inner_text()
    for needle in [
        "单时段", "二选一", "水平偏移时参考上下排列", "垂直偏移时参考左右排列",
        "向左 / 向下按 ← 或 1", "向右 / 向上按 → 或 2",
    ]:
        if needle not in moving_text:
            raise GalleryFailure(f"moving exhibit missing {needle!r}")
    for bad in ["1AFC", "两侧参考固定"]:
        if bad in moving_text:
            raise GalleryFailure(f"moving exhibit still says {bad!r}")

    clear_text = page.locator(
        "article[aria-labelledby='exp-clear-title']"
    ).inner_text()
    if "两段各显示一枚 Gabor" not in clear_text:
        raise GalleryFailure("clear exhibit must describe two sequential intervals")
    if "每次呈现一枚清晰、一枚更淡" in clear_text:
        raise GalleryFailure("clear exhibit still uses the misleading simultaneous phrase")

    trend_text = page.locator(
        "article[aria-labelledby='fig-trend-title']"
    ).inner_text()
    for needle in [
        "三图固定间距", "6 cpd", "同组两次合成完整实验会话",
        "0.34641", "0.387298", "UTC",
    ]:
        if needle not in trend_text:
            raise GalleryFailure(f"FIG.05 body missing {needle!r}")
    trend_data = page.locator(
        '[data-lightbox][data-group="figures"]'
    ).nth(4).evaluate(
        """el => ({
          desc: el.dataset.desc || '',
          alt: el.dataset.alt || '',
          imgAlt: el.querySelector('img') ? el.querySelector('img').alt : '',
        })"""
    )
    for key in ("desc", "alt", "imgAlt"):
        text = trend_data[key]
        for needle in [
            "三图固定间距", "6 cpd", "同组两次合成完整实验会话",
            "0.34641", "0.387298", "UTC",
        ]:
            if needle not in text:
                raise GalleryFailure(f"FIG.05 {key} missing {needle!r}")
    legend_text = page.locator(
        "article[aria-labelledby='fig-weibull-title']"
    ).inner_text()
    for needle in ["baseline", "shallow", "steep", "4AFC", "lapse"]:
        if needle not in legend_text:
            raise GalleryFailure(f"FIG.01 legend correspondence missing {needle!r}")


def check_gabor_plates(page):
    for key in ("a", "b", "c"):
        page.locator(f'label[for="plate-{key}"]').click()
        page.wait_for_function(
            """key => {
              const img = document.querySelector('.plate-' + key + ' img');
              return img && img.complete && img.naturalWidth === 481;
            }""",
            arg=key,
        )
        page.wait_for_timeout(60)
    plates = page.evaluate(
        """() => ['a', 'b', 'c'].map(key => {
          const fig = document.querySelector('.plate-' + key);
          const img = fig.querySelector('.gabor-img');
          const ellipse = fig.querySelector('.gabor-overlay ellipse');
          const circle = fig.querySelector('.gabor-overlay circle');
          return {
            src: img.getAttribute('src'),
            alt: img.alt,
            caption: fig.querySelector('figcaption').innerText,
            transform: ellipse.getAttribute('transform'),
            ellipseCx: ellipse.getAttribute('cx'),
            ellipseCy: ellipse.getAttribute('cy'),
            circleCx: circle.getAttribute('cx'),
            circleCy: circle.getAttribute('cy'),
            width: img.naturalWidth,
            height: img.naturalHeight,
            complete: img.complete,
          };
        })"""
    )
    expected = [
        ("assets/gabor/science-gabor-2cpd-0deg.png", "rotate(0 240.5 240.5)", "垂直条纹"),
        ("assets/gabor/science-gabor-4cpd-90deg.png", "rotate(90 240.5 240.5)", "水平条纹"),
        ("assets/gabor/science-gabor-2p5cpd-30deg.png", "rotate(-30 240.5 240.5)", "朝向右上"),
    ]
    for plate, (src, transform, alt_needle) in zip(plates, expected):
        if plate["src"] != src:
            raise GalleryFailure(f"unexpected Gabor plate src: {plate['src']}")
        if plate["transform"] != transform:
            raise GalleryFailure(
                f"Gabor plate {src} overlay transform is {plate['transform']!r}, "
                f"expected {transform!r}"
            )
        if plate["ellipseCx"] != "240.5" or plate["ellipseCy"] != "240.5":
            raise GalleryFailure(f"Gabor plate {src} ellipse centre moved")
        if plate["circleCx"] != "240.5" or plate["circleCy"] != "240.5":
            raise GalleryFailure(f"Gabor plate {src} centre marker moved")
        if alt_needle not in plate["alt"]:
            raise GalleryFailure(f"Gabor plate {src} alt missing {alt_needle!r}")
        if "载波名义对比度 0.40" not in plate["caption"]:
            raise GalleryFailure(f"Gabor plate {src} caption lacks carrier contrast")
        if not plate["complete"] or plate["width"] != 481 or plate["height"] != 481:
            raise GalleryFailure(f"Gabor plate {src} failed to load 481x481")
    if "空间频率向量" not in plates[2]["alt"]:
        raise GalleryFailure("30° plate alt must state the frequency-vector direction")
    if "中心圆点仍在 (0°, 0°)" not in plates[2]["alt"]:
        raise GalleryFailure("30° plate alt must state the centre does not move")
    if "从水平向右逆时针计，条纹与它垂直" not in page.locator(".anatomy-list").inner_text():
        raise GalleryFailure("anatomy list lacks the corrected direction definition")
    page.locator('label[for="plate-a"]').click()
    page.wait_for_function(
        """() => {
          const img = document.querySelector('.plate-a img');
          return img && img.complete && img.naturalWidth === 481;
        }"""
    )


def verify_lightbox_caption_sync(page, screenshots=None):
    groups = [("identity", 3), ("experiments", 5), ("figures", 6)]
    for group, expected_count in groups:
        triggers = page.locator(f'[data-lightbox][data-group="{group}"]')
        if triggers.count() != expected_count:
            raise GalleryFailure(
                f"group {group} has {triggers.count()} triggers, expected {expected_count}"
            )
        items = page.evaluate(
            """group => Array.from(document.querySelectorAll('[data-lightbox]'))
              .filter(el => (el.dataset.group || '') === group)
              .map(el => ({
                src: el.dataset.src || '',
                original: el.dataset.original || '',
                download: el.dataset.download || '',
                filename: el.dataset.filename || '',
                title: el.dataset.title || '',
                desc: el.dataset.desc || '',
                alt: el.dataset.alt || '',
                imgAlt: el.querySelector('img') ? el.querySelector('img').alt : '',
              }))""",
            group,
        )
        for item in items:
            if not item["title"] or not item["desc"] or not item["alt"]:
                raise GalleryFailure(f"lightbox metadata incomplete for {group}: {item}")
            if item["alt"] != item["imgAlt"]:
                raise GalleryFailure(
                    f"data-alt and img alt differ for {item['src']}"
                )
        triggers.nth(0).focus()
        page.keyboard.press("Enter")
        page.wait_for_function("document.getElementById('lightbox').open")
        for position, item in enumerate(items):
            page.wait_for_function(
                """src => {
                  const img = document.getElementById('lightbox-image');
                  return img.getAttribute('src') === src && img.complete && img.naturalWidth > 0;
                }""",
                arg=item["src"],
            )
            state = page.evaluate(
                """() => ({
                  src: document.getElementById('lightbox-image').getAttribute('src'),
                  alt: document.getElementById('lightbox-image').alt,
                  title: document.getElementById('lightbox-title').textContent,
                  desc: document.getElementById('lightbox-desc').textContent,
                  counter: document.getElementById('lightbox-counter').textContent.trim(),
                  original: document.getElementById('lightbox-original').getAttribute('href'),
                  download: document.getElementById('lightbox-download').getAttribute('href'),
                  filename: document.getElementById('lightbox-download').getAttribute('download'),
                })"""
            )
            expected = {
                "src": item["src"],
                "alt": item["alt"],
                "title": item["title"],
                "desc": item["desc"],
                "counter": f"{position + 1} / {len(items)}",
                "original": item["original"],
                "download": item["download"],
                "filename": item["filename"],
            }
            for key, value in expected.items():
                if state[key] != value:
                    raise GalleryFailure(
                        f"lightbox {group}[{position}] {key} mismatch: "
                        f"{state[key]!r} != {value!r}"
                    )
            if screenshots is not None:
                shot(page, screenshots, f"lightbox-{group}-{position + 1}")
            if position < len(items) - 1:
                page.keyboard.press("ArrowRight")
        page.keyboard.press("Escape")
        page.wait_for_function("!document.getElementById('lightbox').open")
        restored = page.evaluate(
            """group => {
              const active = document.activeElement;
              const first = document.querySelector(`[data-lightbox][data-group="${group}"]`);
              return Boolean(active && first && active === first);
            }""",
            group,
        )
        if not restored:
            raise GalleryFailure(f"lightbox did not restore focus for group {group}")


def lightbox_geometry(page):
    return page.evaluate(
        """() => {
          const rect = (selector) => {
            const el = document.querySelector(selector);
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return {
              left: r.left, top: r.top, right: r.right, bottom: r.bottom,
              width: r.width, height: r.height,
            };
          };
          const wrap = document.getElementById('lightbox-image-wrap');
          const img = document.getElementById('lightbox-image');
         const caption = document.querySelector('.lightbox-caption');
         const hint = document.getElementById('lightbox-scroll-hint');
          const cs = getComputedStyle(wrap);
          return {
            viewport: [innerWidth, innerHeight],
            toolbar: rect('.lightbox-toolbar'),
            wrap: rect('#lightbox-image-wrap'),
            caption: rect('.lightbox-caption'),
           title: rect('#lightbox-title'),
           hint: rect('#lightbox-scroll-hint'),
            image: rect('#lightbox-image'),
            prev: rect('#lightbox-prev'),
            next: rect('#lightbox-next'),
            close: rect('#lightbox-close'),
            fit: rect('#lightbox-zoom-fit'),
            actual: rect('#lightbox-zoom-actual'),
            top: rect('#lightbox-top'),
            zoom: document.getElementById('lightbox').dataset.zoom,
            fitPressed: document.getElementById('lightbox-zoom-fit').getAttribute('aria-pressed'),
            actualPressed: document.getElementById('lightbox-zoom-actual').getAttribute('aria-pressed'),
            wrapClient: [wrap.clientWidth, wrap.clientHeight],
            wrapScroll: [wrap.scrollWidth, wrap.scrollHeight],
            scrollPos: [wrap.scrollLeft, wrap.scrollTop],
           captionScroll: [caption.scrollTop, caption.scrollLeft],
           captionScrollMax: [
             caption.scrollHeight - caption.clientHeight,
             caption.scrollWidth - caption.clientWidth,
           ],
           captionClient: [caption.clientWidth, caption.clientHeight],
           hintHidden: hint.hidden,
           hintText: hint.textContent || '',
           wrapDescribedBy: wrap.getAttribute('aria-describedby') || '',
           counter: document.getElementById('lightbox-counter').textContent.trim(),
           active: document.activeElement
             ? (document.activeElement.id || document.activeElement.tagName)
             : '',
            padding: [
              parseFloat(cs.paddingLeft), parseFloat(cs.paddingTop),
              parseFloat(cs.paddingRight), parseFloat(cs.paddingBottom),
            ],
            natural: [img.naturalWidth, img.naturalHeight],
            src: img.getAttribute('src'),
          };
        }"""
    )


def assert_toolbar_layout(state, label):
    toolbar = state["toolbar"]
    wrap = state["wrap"]
    if toolbar["bottom"] > wrap["top"] + 1 or toolbar["top"] > wrap["top"] + 1:
        raise GalleryFailure(
            f"{label}: lightbox toolbar overlaps the canvas: "
            f"toolbar={toolbar}, wrap={wrap}"
        )
    if wrap["width"] < 80 or wrap["height"] < 30:
        raise GalleryFailure(f"{label}: lightbox canvas too small: {wrap}")
    hint = state.get("hint")
    if (
        hint is not None
        and not state.get("hintHidden", True)
        and hint["bottom"] > wrap["top"] + 1
    ):
        raise GalleryFailure(f"{label}: scroll hint overlaps the canvas")
    for key in ("prev", "next", "close", "fit", "actual", "top"):
        button = state[key]
        if button is None:
            raise GalleryFailure(f"{label}: missing toolbar control {key}")
        if button["width"] < 24 or button["height"] < 40:
            raise GalleryFailure(f"{label}: toolbar control {key} too small: {button}")
        if button["top"] < toolbar["top"] - 1 or button["bottom"] > toolbar["bottom"] + 1:
            raise GalleryFailure(f"{label}: toolbar control {key} outside toolbar")
        if button["right"] > toolbar["right"] + 1 or button["left"] < toolbar["left"] - 1:
            raise GalleryFailure(f"{label}: toolbar control {key} clipped horizontally")
        if button["bottom"] > wrap["top"] + 1:
            raise GalleryFailure(f"{label}: control {key} overlaps canvas")


def check_lightbox_zoom_and_scroll(browser, gallery_url, screenshots):
    configurations = [
        ("desktop", {"width": 1440, "height": 900}, 1, "fit", False),
        ("mobile", {"width": 390, "height": 844}, 1, "actual", True),
        ("zoom200", {"width": 720, "height": 450}, 2, "actual", True),
    ]

    def record(page, name):
        if screenshots is not None:
            shot(page, screenshots, name)

    def assert_scroll_reset(state, label, context_label):
        if abs(state["scrollPos"][0]) > 0.5 or abs(state["scrollPos"][1]) > 0.5:
            raise GalleryFailure(
                f"{label}: {context_label} did not reset image scroll: "
                f"{state['scrollPos']}"
            )
        if (
            abs(state["captionScroll"][0]) > 0.5
            or abs(state["captionScroll"][1]) > 0.5
        ):
            raise GalleryFailure(
                f"{label}: {context_label} did not reset caption scroll: "
                f"{state['captionScroll']}"
            )

    def assert_title_visible(state, label, context_label):
        title = state["title"]
        caption = state["caption"]
        if title["top"] < caption["top"] - 1 or title["bottom"] > caption["bottom"] + 1:
            raise GalleryFailure(
                f"{label}: {context_label} left the title clipped in the caption: "
                f"title={title}, caption={caption}"
            )

    for label, viewport, dpr, expected_default, expect_overflow in configurations:
        context = browser.new_context(
            viewport=viewport,
            device_scale_factor=dpr,
            color_scheme="light",
            is_mobile=viewport["width"] <= 480,
            has_touch=viewport["width"] <= 480,
        )
        try:
            page = context.new_page()
            monitor = Monitor(
                f"http://127.0.0.1:{urlsplit(gallery_url).port}",
                gallery_url,
                f"lightbox-{label}",
            )
            monitor.attach(page)
            load_gallery(page, gallery_url, monitor)
            trigger = page.locator(
                '[data-lightbox][data-group="figures"]'
            ).nth(3)
            trigger.scroll_into_view_if_needed()
            trigger.focus()
            page.keyboard.press("Enter")
            page.wait_for_function("document.getElementById('lightbox').open")
            page.wait_for_function(
                """() => {
                  const img = document.getElementById('lightbox-image');
                  return img.complete && img.naturalWidth > 0
                    && img.getAttribute('src').endsWith('staircase-robustness.svg');
                }"""
            )
            state = lightbox_geometry(page)
            if state["zoom"] != expected_default:
                raise GalleryFailure(
                    f"{label}: default zoom {state['zoom']!r}, "
                    f"expected {expected_default!r}"
                )
            if (state["fitPressed"] == "true") != (expected_default == "fit"):
                raise GalleryFailure(f"{label}: fit aria-pressed does not match default")
            if (state["actualPressed"] == "true") != (expected_default == "actual"):
                raise GalleryFailure(f"{label}: actual aria-pressed does not match default")
            assert_toolbar_layout(state, label)
            if state["hintHidden"] != (not expect_overflow):
                raise GalleryFailure(
                    f"{label}: initial scroll hint visibility mismatch: "
                    f"hidden={state['hintHidden']}, overflow={expect_overflow}"
                )
            if expect_overflow:
                if "上一张" not in state["hintText"] or "下一张" not in state["hintText"]:
                    raise GalleryFailure(
                        f"{label}: horizontal scroll hint lacks toolbar switch guidance: "
                        f"{state['hintText']!r}"
                    )
                if "lightbox-scroll-hint" not in state["wrapDescribedBy"]:
                    raise GalleryFailure(
                        f"{label}: overflow canvas is not described by the scroll hint"
                    )
            if state["image"]["top"] < state["wrap"]["top"] + state["padding"][1] - 1.5:
                raise GalleryFailure(f"{label}: image top clipped at initial scroll")
            if state["image"]["left"] < state["wrap"]["left"] + state["padding"][0] - 1.5:
                raise GalleryFailure(f"{label}: image left clipped at initial scroll")
            if expected_default == "actual":
                record(page, f"lightbox-fig4-{label}-actual")
            else:
                record(page, f"lightbox-fig4-{label}-fit")

            page.locator("#lightbox-zoom-fit").click()
            page.wait_for_function(
                "document.getElementById('lightbox').dataset.zoom === 'fit'"
            )
            page.wait_for_timeout(80)
            fit_state = lightbox_geometry(page)
            assert_toolbar_layout(fit_state, f"{label}-fit")
            inner_width = (
                fit_state["wrapClient"][0]
                - fit_state["padding"][0]
                - fit_state["padding"][2]
            )
            if fit_state["image"]["width"] > inner_width + 1.5:
                raise GalleryFailure(
                    f"{label}: fit image exceeds canvas width: "
                    f"{fit_state['image']['width']} > {inner_width}"
                )
            if fit_state["fitPressed"] != "true" or fit_state["actualPressed"] != "false":
                raise GalleryFailure(f"{label}: fit button state wrong")
            if not fit_state["hintHidden"]:
                raise GalleryFailure(f"{label}: fit mode should hide the horizontal scroll hint")
            if fit_state["wrapDescribedBy"]:
                raise GalleryFailure(f"{label}: fit canvas still references the scroll hint")
            assert_scroll_reset(fit_state, label, "fit switch")
            if expect_overflow:
                fit_canvas_height = (
                    fit_state["image"]["height"]
                    + fit_state["padding"][1]
                    + fit_state["padding"][3]
                )
                if fit_state["wrap"]["height"] > fit_canvas_height + 2.5:
                    raise GalleryFailure(
                        f"{label}: small-screen fit leaves an empty black band: "
                        f"wrap={fit_state['wrap']['height']}, image={fit_canvas_height}"
                    )
            record(page, f"lightbox-fig4-{label}-fit")

            page.locator("#lightbox-zoom-actual").click()
            page.wait_for_function(
                "document.getElementById('lightbox').dataset.zoom === 'actual'"
            )
            page.wait_for_timeout(80)
            actual_state = lightbox_geometry(page)
            assert_toolbar_layout(actual_state, f"{label}-actual")
            if abs(actual_state["image"]["width"] - actual_state["natural"][0]) > 3:
                raise GalleryFailure(
                    f"{label}: actual size width {actual_state['image']['width']} "
                    f"differs from natural {actual_state['natural'][0]}"
                )
            if actual_state["fitPressed"] != "false" or actual_state["actualPressed"] != "true":
                raise GalleryFailure(f"{label}: actual button state wrong")
            if expect_overflow:
                if actual_state["wrapScroll"][0] <= actual_state["wrapClient"][0] + 1:
                    raise GalleryFailure(
                        f"{label}: expected FIG.04 to overflow horizontally at actual size: "
                        f"scroll={actual_state['wrapScroll'][0]}, "
                        f"client={actual_state['wrapClient'][0]}"
                    )
                if actual_state["hintHidden"]:
                    raise GalleryFailure(f"{label}: overflow canvas hides its scroll hint")
                if "lightbox-scroll-hint" not in actual_state["wrapDescribedBy"]:
                    raise GalleryFailure(f"{label}: overflow canvas lost aria-describedby")
            else:
                if not actual_state["hintHidden"]:
                    raise GalleryFailure(f"{label}: non-overflow desktop canvas shows scroll hint")
            record(page, f"lightbox-fig4-{label}-actual-top")

            page.locator("#lightbox-image-wrap").focus()
            page.wait_for_timeout(40)
            page.keyboard.press("End")
            page.wait_for_timeout(80)
            page.keyboard.press("Home")
            page.wait_for_timeout(80)
            home_state = lightbox_geometry(page)
            if home_state["scrollPos"][1] > 0.5:
                raise GalleryFailure(
                    f"{label}: Home did not return the scroll region to the top: "
                    f"{home_state['scrollPos']}"
                )
            if home_state["image"]["top"] < home_state["wrap"]["top"] + home_state["padding"][1] - 1.5:
                raise GalleryFailure(
                    f"{label}: image top clipped after Home in the scroll region"
                )

            if expect_overflow:
                before = lightbox_geometry(page)
                before_counter = before["counter"]
                before_src = before["src"]
                max_left = before["wrapScroll"][0] - before["wrapClient"][0]
                if max_left <= 0:
                    raise GalleryFailure(f"{label}: no horizontal range for keyboard scroll")
                presses = 0
                while presses < 120:
                    current = lightbox_geometry(page)
                    if current["scrollPos"][0] >= max_left - 1:
                        break
                    previous_left = current["scrollPos"][0]
                    page.keyboard.press("ArrowRight")
                    page.wait_for_timeout(35)
                    after = lightbox_geometry(page)
                    if after["counter"] != before_counter or after["src"] != before_src:
                        raise GalleryFailure(
                            f"{label}: ArrowRight on the overflowing canvas changed figure: "
                            f"{before_counter} {before_src} -> "
                            f"{after['counter']} {after['src']}"
                        )
                    if (
                        after["scrollPos"][0] <= previous_left + 0.25
                        and previous_left < max_left - 1
                    ):
                        raise GalleryFailure(
                            f"{label}: ArrowRight did not scroll the focused canvas "
                            f"(press {presses + 1}): {previous_left} -> "
                            f"{after['scrollPos'][0]}"
                        )
                    presses += 1
                final = lightbox_geometry(page)
                if final["counter"] != before_counter or final["src"] != before_src:
                    raise GalleryFailure(
                        f"{label}: keyboard scrolling reached the edge on another figure: "
                        f"{final['counter']} {final['src']}"
                    )
                if final["scrollPos"][0] < max_left - 1:
                    raise GalleryFailure(
                        f"{label}: keyboard arrows did not reach the right edge after "
                        f"{presses} presses: {final['scrollPos'][0]} / {max_left}"
                    )
                if final["image"]["right"] > final["wrap"]["right"] + 1.5:
                    raise GalleryFailure(
                        f"{label}: right edge/legend still clipped after keyboard scroll"
                    )
                record(page, f"lightbox-fig4-{label}-actual-right")

                page.keyboard.press("End")
                page.wait_for_timeout(80)
                bottom_state = lightbox_geometry(page)
                if bottom_state["image"]["right"] > bottom_state["wrap"]["right"] + 1.5:
                    raise GalleryFailure(
                        f"{label}: bottom/right corner unreachable horizontally"
                    )
                if bottom_state["image"]["bottom"] > bottom_state["wrap"]["bottom"] + 1.5:
                    raise GalleryFailure(
                        f"{label}: bottom corner unreachable vertically"
                    )
                record(page, f"lightbox-fig4-{label}-actual-bottom")

                page.keyboard.press("Home")
                page.wait_for_timeout(80)
                back_top = lightbox_geometry(page)
                if back_top["scrollPos"][1] > 0.5:
                    raise GalleryFailure(
                        f"{label}: Home did not return the scroll region to the top: "
                        f"{back_top['scrollPos']}"
                    )
                if back_top["image"]["top"] < back_top["wrap"]["top"] + back_top["padding"][1] - 1.5:
                    raise GalleryFailure(
                        f"{label}: image top clipped after Home in the scroll region"
                    )

                page.keyboard.press("ArrowLeft")
                page.wait_for_timeout(60)
                left_state = lightbox_geometry(page)
                if left_state["scrollPos"][0] >= final["scrollPos"][0] - 0.5:
                    raise GalleryFailure(
                        f"{label}: ArrowLeft did not scroll the focused canvas left"
                    )
                if left_state["counter"] != before_counter or left_state["src"] != before_src:
                    raise GalleryFailure(
                        f"{label}: ArrowLeft on the overflowing canvas changed figure"
                    )

            page.locator("#lightbox-next").focus()
            page.keyboard.press("Enter")
            page.wait_for_function(
                "document.getElementById('lightbox-image').getAttribute('src').endsWith('lab-history-trend.webp')"
            )
            page.wait_for_function(
                """() => {
                  const img = document.getElementById('lightbox-image');
                  return img.complete && img.naturalWidth > 0;
                }"""
            )
            page.wait_for_timeout(80)
            switched = lightbox_geometry(page)
            if switched["counter"] != "5 / 6":
                raise GalleryFailure(
                    f"{label}: toolbar next changed to {switched['counter']!r}, expected '5 / 6'"
                )
            assert_scroll_reset(switched, label, "toolbar image switch")
            if switched["image"]["top"] < switched["wrap"]["top"] + switched["padding"][1] - 1.5:
                raise GalleryFailure(f"{label}: switched image top is clipped")
            record(page, f"lightbox-fig4-{label}-switch")

            page.keyboard.press("ArrowLeft")
            page.wait_for_function(
                "document.getElementById('lightbox-image').getAttribute('src').endsWith('staircase-robustness.svg')"
            )
            page.wait_for_function(
                """() => {
                  const img = document.getElementById('lightbox-image');
                  return img.complete && img.naturalWidth > 0;
                }"""
            )
            page.wait_for_timeout(80)
            toolbar_back = lightbox_geometry(page)
            if toolbar_back["counter"] != "4 / 6":
                raise GalleryFailure(
                    f"{label}: toolbar arrow did not switch back: "
                    f"{toolbar_back['counter']!r}"
                )
            assert_scroll_reset(toolbar_back, label, "toolbar arrow switch")

            page.locator("#lightbox-download").focus()
            page.wait_for_timeout(80)
            before_caption_switch = lightbox_geometry(page)
            if (
                before_caption_switch["captionScrollMax"][0] > 0.5
                and before_caption_switch["captionScroll"][0] < 0.5
            ):
                raise GalleryFailure(
                    f"{label}: focusing the download link did not scroll the caption"
                )
            page.keyboard.press("ArrowRight")
            page.wait_for_function(
                "document.getElementById('lightbox-image').getAttribute('src').endsWith('lab-history-trend.webp')"
            )
            page.wait_for_function(
                """() => {
                  const img = document.getElementById('lightbox-image');
                  return img.complete && img.naturalWidth > 0;
                }"""
            )
            page.wait_for_timeout(80)
            caption_switched = lightbox_geometry(page)
            if caption_switched["counter"] != "5 / 6":
                raise GalleryFailure(
                    f"{label}: caption-link ArrowRight changed to "
                    f"{caption_switched['counter']!r}"
                )
            assert_scroll_reset(caption_switched, label, "caption-link image switch")
            assert_title_visible(caption_switched, label, "caption-link image switch")
            if caption_switched["active"] != "lightbox-title":
                raise GalleryFailure(
                    f"{label}: switching from a caption link left focus on "
                    f"{caption_switched['active']!r}, expected lightbox-title"
                )
            record(page, f"lightbox-fig4-{label}-caption-switch")

            page.keyboard.press("Escape")
            page.wait_for_function("!document.getElementById('lightbox').open")
            restored = trigger.evaluate("""el => document.activeElement === el""")
            if not restored:
                raise GalleryFailure(f"{label}: Escape did not restore trigger focus")

            page.keyboard.press("Enter")
            page.wait_for_function("document.getElementById('lightbox').open")
            page.wait_for_function(
                """() => {
                  const img = document.getElementById('lightbox-image');
                  return img.complete && img.naturalWidth > 0
                    && img.getAttribute('src').endsWith('staircase-robustness.svg');
                }"""
            )
            page.wait_for_timeout(80)
            reopen_state = lightbox_geometry(page)
            assert_scroll_reset(reopen_state, label, "reopen")
            assert_title_visible(reopen_state, label, "reopen")
            if reopen_state["active"] != "lightbox-close":
                raise GalleryFailure(
                    f"{label}: reopen focus is {reopen_state['active']!r}, expected close"
                )
            record(page, f"lightbox-fig4-{label}-reopen")

            page.locator("#lightbox-download").focus()
            page.wait_for_timeout(60)
            wrap_box = page.locator("#lightbox-image-wrap").bounding_box()
            page.mouse.move(
                wrap_box["x"] + wrap_box["width"] / 2,
                wrap_box["y"] + wrap_box["height"] / 2,
            )
            page.mouse.wheel(3000, 0)
            page.wait_for_timeout(120)
            page.mouse.wheel(0, 3000)
            page.wait_for_timeout(120)
            before_top = lightbox_geometry(page)
            if expect_overflow and before_top["scrollPos"][0] <= 0.5:
                raise GalleryFailure(f"{label}: wheel did not move the canvas right")
            if expect_overflow and before_top["scrollPos"][1] <= 0.5:
                raise GalleryFailure(f"{label}: wheel did not move the canvas down")
            if (
                before_top["captionScrollMax"][0] > 0.5
                and before_top["captionScroll"][0] <= 0.5
            ):
                raise GalleryFailure(
                    f"{label}: caption did not scroll before top alignment"
                )

            page.locator("#lightbox-top").click()
            page.wait_for_timeout(80)
            top_state = lightbox_geometry(page)
            assert_scroll_reset(top_state, label, "top alignment")
            if top_state["image"]["top"] < top_state["wrap"]["top"] + top_state["padding"][1] - 1.5:
                raise GalleryFailure(f"{label}: top alignment still clips image top")
            assert_title_visible(top_state, label, "top alignment")
            if top_state["active"] != "lightbox-top":
                raise GalleryFailure(
                    f"{label}: top alignment focus is {top_state['active']!r}"
                )
            record(page, f"lightbox-fig4-{label}-align")

            page.locator("#lightbox-download").focus()
            page.wait_for_timeout(80)
            link_visibility = page.evaluate(
                """() => {
                  const link = document.getElementById('lightbox-download');
                  const caption = document.querySelector('.lightbox-caption');
                  const lr = link.getBoundingClientRect();
                  const cr = caption.getBoundingClientRect();
                  return {
                    linkTop: lr.top, linkBottom: lr.bottom,
                    capTop: cr.top, capBottom: cr.bottom,
                    capScrollTop: caption.scrollTop, capScrollHeight: caption.scrollHeight,
                    capClientHeight: caption.clientHeight,
                    active: document.activeElement === link,
                  };
                }"""
            )
            if not link_visibility["active"]:
                raise GalleryFailure(f"{label}: download link is not focusable")
            if (
                link_visibility["linkBottom"] > link_visibility["capBottom"] + 1
                or link_visibility["linkTop"] < link_visibility["capTop"] - 1
            ):
                raise GalleryFailure(
                    f"{label}: caption footnote link not scrolled into view: "
                    f"{link_visibility}"
                )
            record(page, f"lightbox-fig4-{label}-links")

            page.keyboard.press("Escape")
            page.wait_for_function("!document.getElementById('lightbox').open")
            restored = trigger.evaluate("""el => document.activeElement === el""")
            if not restored:
                raise GalleryFailure(f"{label}: final Escape did not restore trigger focus")
            monitor.assert_clean()
        finally:
            context.close()


def check_hero_direct_entry(browser, gallery_url, screenshots):
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=1,
        color_scheme="light",
        is_mobile=True,
        has_touch=True,
    )
    try:
        page = context.new_page()
        monitor = Monitor(
            f"http://127.0.0.1:{urlsplit(gallery_url).port}",
            gallery_url,
            "hero-mobile",
        )
        monitor.attach(page)
        load_gallery(page, gallery_url, monitor)
        order = page.evaluate(
            """() => ({
              gabor: document.getElementById('gabor').offsetTop,
              experiments: document.getElementById('experiments').offsetTop,
              identity: document.getElementById('identity').offsetTop,
              figures: document.getElementById('figures').offsetTop,
            })"""
        )
        if not (order["gabor"] < order["experiments"] < order["identity"] < order["figures"]):
            raise GalleryFailure(f"unexpected section order offsets: {order}")
        page.locator(".hero-actions .button.primary").click()
        page.wait_for_timeout(220)
        landed = page.evaluate(
            """() => {
              const gabor = document.getElementById('gabor').getBoundingClientRect();
              const identity = document.getElementById('identity').getBoundingClientRect();
              return {
                gaborTop: gabor.top,
                identityTop: identity.top,
                viewport: innerHeight,
                scrollY: scrollY,
                identityOffset: document.getElementById('identity').offsetTop,
              };
            }"""
        )
        if not (0 <= landed["gaborTop"] <= 120):
            raise GalleryFailure(f"hero CTA did not land on Gabor section: {landed}")
        if landed["identityTop"] < landed["viewport"] * 0.8:
            raise GalleryFailure(f"hero CTA landed with covers visible: {landed}")
        if landed["scrollY"] >= landed["identityOffset"]:
            raise GalleryFailure(f"hero CTA scrolled past covers: {landed}")
        if screenshots is not None:
            shot(page, screenshots, "mobile-hero-to-gabor")
        monitor.assert_clean()
    finally:
        context.close()


def check_staircase_robustness_svg(gallery: Path):
    path = gallery / "assets" / "figures" / "staircase-robustness.svg"
    root = ET.fromstring(path.read_text(encoding="utf-8"))
    ns = {"svg": "http://www.w3.org/2000/svg"}
    ticks = {}
    for element in root.findall(".//svg:text", ns):
        value = (element.text or "").strip()
        if (
            element.attrib.get("y") == "368.0"
            and element.attrib.get("font-size") == "10"
            and element.attrib.get("text-anchor") == "middle"
            and value.isdigit()
        ):
            ticks[int(value)] = float(element.attrib["x"])
    if sorted(ticks) != [1, 10, 20, 30, 40, 50, 60]:
        raise GalleryFailure(f"FIG.04 tick set is not 1..60: {sorted(ticks)}")
    for trial, expected in ((1, 560.0), (10, 618.0), (60, 940.0)):
        if abs(ticks[trial] - expected) > 0.11:
            raise GalleryFailure(
                f"FIG.04 tick {trial} at {ticks[trial]}, expected {expected}"
            )
    lengths = {"#0072b2": 12, "#d55e00": 12, "#009e73": 30, "#cc79a7": 60}
    polylines = {}
    for element in root.findall(".//svg:polyline", ns):
        points = [
            tuple(float(part) for part in point.split(","))
            for point in element.attrib.get("points", "").split()
        ]
        polylines[element.attrib.get("stroke", "")] = points
    for color, expected_count in lengths.items():
        points = polylines.get(color)
        if points is None or len(points) != expected_count:
            raise GalleryFailure(
                f"FIG.04 curve {color} has {len(points) if points else 0} points, "
                f"expected {expected_count}"
            )
        if abs(points[0][0] - ticks[1]) > 0.11:
            raise GalleryFailure(f"FIG.04 {color} trial 1 is not aligned to tick 1")
        if expected_count >= 10 and abs(points[9][0] - ticks[10]) > 0.11:
            raise GalleryFailure(f"FIG.04 {color} trial 10 is not aligned to tick 10")
    sixty = polylines["#cc79a7"]
    if abs(sixty[59][0] - ticks[60]) > 0.11:
        raise GalleryFailure("FIG.04 trial 60 is not aligned to tick 60")
    if abs(sixty[10][0] - 624.4) > 0.11 or abs(sixty[10][0] - ticks[10]) < 0.5:
        raise GalleryFailure(
            "FIG.04 trial 11 is not distinct from the tick 10 position: "
            f"trial11={sixty[10][0]}, tick10={ticks[10]}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=repo_root())
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--site", type=Path)
    parser.add_argument("--prefix", default=EXPECTED_GALLERY_PREFIX)
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--report", type=Path)
    target.add_argument(
        "--static-only", action="store_true",
        help="Check source gallery, asset digests and FIG.04 without launching Chromium",
    )
    args = parser.parse_args()

    if sys.platform != "linux":
        raise SystemExit("Run tests/gallery_site.py in Linux or WSL with Linux Chromium")
    repo = args.repo.resolve()
    prefix = "/" + args.prefix.strip("/") + "/"
    gallery_url = prefix + "gallery/"
    manifest = check_gallery_tree(repo)
    check_staircase_robustness_svg(repo / "gallery")
    report: dict = {
        "gallery": prefix + "gallery/",
        "manifest_assets": len(manifest["assets"]),
        "fixed_commits": manifest["fixed_commits"],
        "checks": {},
    }
    print(f"static tree: ok ({len(manifest['assets'])} manifest assets)", flush=True)
    print("staircase figure: ok (1/10/60 ticks aligned with points)", flush=True)
    if args.static_only:
        return 0

    with staged_site(args, repo) as site:
        server, origin_root = start_local_site(site, prefix)
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            request = urllib.request.Request(
                origin + gallery_url,
                headers={"User-Agent": "GaborSight-gallery-check"},
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                if response.status != 200:
                    raise GalleryFailure(f"gallery URL returned HTTP {response.status}")

            with headless_browser() as browser:
                report["browser"] = browser.version

                # Core interaction checks in the light desktop context.
                context = browser.new_context(
                    viewport={"width": 1440, "height": 900},
                    device_scale_factor=1,
                    color_scheme="light",
                )
                try:
                    page = context.new_page()
                    monitor = Monitor(
                        origin, origin + gallery_url, "gallery"
                    )
                    monitor.attach(page)
                    load_gallery(page, origin + gallery_url, monitor)
                    check_content_in_dom(page)
                    check_gabor_plates(page)
                    check_gallery_interactions(page, origin + gallery_url)
                    verify_lightbox_caption_sync(page, args.screenshots)
                    monitor.assert_clean()
                    check_links(
                        page, origin + gallery_url, origin, prefix,
                        (site / "repro/index.html").is_file(),
                    )
                    report["checks"]["interactions_and_links"] = {
                        "requests": len(monitor.requests),
                        "responses": len(monitor.responses),
                        "lab_routes": len(LAB_ROUTES),
                    }
                    # Keep a screenshot of the lightbox open at desktop size.
                    if args.screenshots is not None:
                        trigger = page.locator(
                            '[data-lightbox][data-group="identity"]'
                        ).first
                        trigger.click()
                        page.wait_for_function("document.getElementById('lightbox').open")
                        shot(page, args.screenshots, "lightbox-open-1440x900-dpr1")
                        page.locator("#lightbox-close").click()
                        page.wait_for_function("!document.getElementById('lightbox').open")
                finally:
                    context.close()

                # Multiple viewports, DPR and colour schemes.
                viewports = [
                    (
                        "desktop-light-1440x900-dpr1",
                        {"width": 1440, "height": 900},
                        1,
                        "light",
                    ),
                    (
                        "desktop-dark-1440x900-dpr1",
                        {"width": 1440, "height": 900},
                        1,
                        "dark",
                    ),
                    (
                        "desktop-light-1920x1080-dpr2",
                        {"width": 1920, "height": 1080},
                        2,
                        "light",
                    ),
                    (
                        "mobile-light-390x844-dpr1",
                        {"width": 390, "height": 844},
                        1,
                        "light",
                    ),
                    (
                        "mobile-dark-390x844-dpr1",
                        {"width": 390, "height": 844},
                        1,
                        "dark",
                    ),
                    (
                        "zoom-200-720x450-dpr2",
                        {"width": 720, "height": 450},
                        2,
                        "light",
                    ),
                ]
                viewport_reports = {}
                for name, viewport, dpr, scheme in viewports:
                    result = capture_viewport(
                        browser,
                        origin + gallery_url,
                        name,
                        viewport=viewport,
                        dpr=dpr,
                        scheme=scheme,
                        monitor_factory=lambda label: Monitor(
                            origin, origin + gallery_url, label
                        ),
                        screenshots=args.screenshots,
                    )
                    viewport_reports[name] = result["metrics"]
                    report.setdefault("viewports", {})[name] = {
                        "requests": result["requests"],
                        "responses": result["responses"],
                        "images": result["images"],
                    }
                    print(
                        f"viewport {name}: ok ({result['images']} images, "
                        f"{result['requests']} requests)",
                        flush=True,
                    )

                check_hero_direct_entry(
                    browser, origin + gallery_url, args.screenshots
                )
                print("hero direct entry: ok (390px -> #gabor before covers)", flush=True)
                check_lightbox_zoom_and_scroll(
                    browser, origin + gallery_url, args.screenshots
                )
                report["checks"]["lightbox_zoom_scroll"] = {
                    "viewports": ["desktop", "mobile", "zoom200"]
                }
                print("lightbox toolbar/zoom/scroll: ok (3 viewports)", flush=True)

                # Render the actual Lab app through the gallery's relative links.
                lab_report = browse_lab_routes(
                    browser, origin, prefix, origin + gallery_url
                )
                report["checks"]["lab_routes"] = lab_report
                print(
                    f"lab routes: ok ({len(lab_report['routes'])} experiment routes + history + return)",
                    flush=True,
                )
                report["viewport_metrics"] = viewport_reports
        finally:
            server.shutdown()
            server.server_close()

    report["result"] = "ok"
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    elif args.screenshots is not None:
        args.screenshots.mkdir(parents=True, exist_ok=True)
        (args.screenshots / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    print("gallery verification: ok", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except GalleryFailure as error:
        print(f"gallery verification FAILED: {error}", file=sys.stderr)
        raise SystemExit(1)
