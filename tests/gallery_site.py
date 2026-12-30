#!/usr/bin/env python3
"""Static and browser verification for gallery/ under the Pages subpath.

Runs in Linux or WSL with the isolated headless Chromium used by the other Lab
browser tests. It stages the gallery inside a copy of a built Lab site (or a
temporary site built from the current checkout) and serves it at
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
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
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
    for name, commit in commits.items():
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise GalleryFailure(f"invalid fixed commit for {name}: {commit}")
    html = index.read_text(encoding="utf-8")
    assets = manifest.get("assets", [])
    if not assets:
        raise GalleryFailure("manifest has no assets")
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
        if entry.get("source", {}).get("commit") not in commits.values():
            raise GalleryFailure(f"asset source commit not in fixed_commits: {relative}")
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
        gallery_target = site / "gallery"
        if gallery_target.exists():
            shutil.rmtree(gallery_target)
        shutil.copytree(repo / "gallery", gallery_target)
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


def check_links(page, gallery_url: str, origin: str, prefix: str, monitor: Monitor):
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
    missing = LAB_ROUTES - lab_links
    unexpected = lab_links - LAB_ROUTES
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
        if viewport["width"] >= 1000:
            jump(page, "#gabor")
            shot(page, screenshots, f"{name}-gabor")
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=repo_root())
    parser.add_argument("--site", type=Path)
    parser.add_argument("--prefix", default=EXPECTED_GALLERY_PREFIX)
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    if sys.platform != "linux":
        raise SystemExit("Run tests/gallery_site.py in Linux or WSL with Linux Chromium")
    repo = args.repo.resolve()
    prefix = "/" + args.prefix.strip("/") + "/"
    gallery_url = prefix + "gallery/"
    manifest = check_gallery_tree(repo)
    report: dict = {
        "gallery": prefix + "gallery/",
        "manifest_assets": len(manifest["assets"]),
        "fixed_commits": manifest["fixed_commits"],
        "checks": {},
    }
    print(f"static tree: ok ({len(manifest['assets'])} manifest assets)", flush=True)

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
                    check_gallery_interactions(page, origin + gallery_url)
                    monitor.assert_clean()
                    check_links(
                        page, origin + gallery_url, origin, prefix, monitor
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
