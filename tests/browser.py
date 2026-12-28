"""One ephemeral Linux Chromium process, no connection to a desktop session."""
import os
import sys
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright


@contextmanager
def headless_playwright():
    if sys.platform != "linux":
        raise RuntimeError("Run the browser checks in Linux or WSL with Linux Chromium")
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET", "XAUTHORITY",
                 "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "MIR_SOCKET", "PWDEBUG"):
        os.environ.pop(name, None)
    executable = os.getenv("CHROMIUM_PATH")
    if executable:
        with Path(executable).open("rb") as binary:
            if binary.read(4) != b"\x7fELF":
                raise RuntimeError("CHROMIUM_PATH must point to a Linux Chromium binary")
    with sync_playwright() as playwright:
        yield playwright


@contextmanager
def headless_browser():
    with headless_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True, executable_path=os.getenv("CHROMIUM_PATH") or None)
        try:
            yield browser
        finally:
            browser.close()
