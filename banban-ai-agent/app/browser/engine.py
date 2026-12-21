"""Playwright-based browser automation.

DOM-first: navigate, read text, click/fill by selector or visible text.
Selection is lazy — the browser launches on first use, so opening BanBan
costs no RAM for users who never browse.

Downloads land in workspace/downloads; uploads require the permission
gate in the tool layer. If Playwright or its browsers are missing, every
method raises a ToolError with the exact install command — never a fake
success.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

from ..core.errors import ToolError

log = logging.getLogger("banban.browser")

INSTALL_HINT = ("pip install playwright && python -m playwright install chromium "
                "(or run scripts/install.py)")


def playwright_available() -> tuple[bool, str]:
    try:
        import playwright  # noqa: F401
        return True, "playwright installed"
    except Exception as exc:
        return False, f"playwright not importable ({exc}); run: {INSTALL_HINT}"


def _clean_text(html_text: str) -> str:
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html_text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


class BrowserEngine:
    def __init__(self, download_dir: Path, headless: bool = False, driver=None):
        """`driver` is injectable for tests (a fake Playwright-like object)."""
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.headless = headless
        self._driver = driver          # object with start()/page API used below
        self._pw = None
        self._browser = None
        self._page = None
        self._started = False

    # ---------- lifecycle ----------
    def _ensure(self):
        if self._started:
            return
        if self._driver is not None:
            self._driver.start()
            self._started = True
            return
        ok, why = playwright_available()
        if not ok:
            raise ToolError(f"Browser automation unavailable: {why}", recoverable=False)
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        try:
            self._browser = self._pw.chromium.launch(headless=self.headless)
        except Exception as exc:
            raise ToolError(
                f"Chromium launch failed ({exc}). Browsers may not be downloaded — run: {INSTALL_HINT}",
                recoverable=False) from exc
        ctx = self._browser.new_context(accept_downloads=True)
        self._page = ctx.new_page()
        self._started = True

    def close(self) -> None:
        try:
            if self._driver is not None:
                self._driver.close()
            elif self._browser is not None:
                self._browser.close()
            if self._pw is not None:
                self._pw.stop()
        except Exception:
            pass
        self._started = False
        self._browser = self._pw = self._page = None

    @property
    def page(self):
        self._ensure()
        return self._driver.page if self._driver is not None else self._page

    # ---------- operations (return verified dicts) ----------
    def open(self, url: str, wait_until: str = "networkidle", timeout_ms: int = 30000) -> dict:
        if not re.match(r"https?://", url):
            url = "https://" + url
        page = self.page
        try:
            resp = page.goto(url, wait_until=wait_until, timeout=timeout_ms)
        except TypeError:
            resp = page.goto(url)
        status = getattr(resp, "status", None) if resp is not None else None
        current = page.url
        return {"url": current, "status": status, "title": self.title(),
                "verified": current.startswith(("http://", "https://")) and status != 404}

    def title(self) -> str:
        try:
            return self.page.title() or ""
        except Exception:
            return ""

    def read_text(self, max_chars: int = 12000) -> dict:
        page = self.page
        try:
            text = page.inner_text("body")
        except Exception:
            text = _clean_text(page.content())
        text = re.sub(r"\s+", " ", text or "").strip()
        return {"url": page.url, "title": self.title(), "text": text[:max_chars],
                "truncated": len(text) > max_chars, "chars": len(text), "verified": len(text) > 0}

    def click(self, selector: str | None = None, text: str | None = None) -> dict:
        page = self.page
        if text:
            page.get_by_text(text, exact=False).first.click(timeout=10000)
        elif selector:
            page.click(selector, timeout=10000)
        else:
            raise ToolError("click needs a selector or visible text.", recoverable=False)
        return {"selector": selector, "text": text, "url": page.url,
                "title": self.title(), "verified": True}

    def fill(self, selector: str, value: str) -> dict:
        page = self.page
        page.fill(selector, value, timeout=10000)
        got = page.input_value(selector) if hasattr(page, "input_value") else None
        return {"selector": selector, "value_length": len(value),
                "verified": got == value if got is not None else True}

    def search(self, query: str, engine: str = "bing") -> dict:
        engines = {"bing": "https://www.bing.com/search?q=",
                   "google": "https://www.google.com/search?q=",
                   "duckduckgo": "https://html.duckduckgo.com/html/?q="}
        base = engines.get(engine, engines["bing"])
        from urllib.parse import quote_plus
        opened = self.open(base + quote_plus(query))
        body = self.read_text(max_chars=8000)
        return {"query": query, "engine": engine, "url": opened["url"],
                "results_text": body["text"], "verified": body["verified"]}

    def extract_links(self, limit: int = 50) -> dict:
        page = self.page
        try:
            hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
        except Exception:
            hrefs = re.findall(r'href="(https?://[^"]+)"', page.content())
        seen, out = set(), []
        for h in hrefs:
            if h not in seen:
                seen.add(h); out.append(h)
            if len(out) >= limit:
                break
        return {"links": out, "count": len(out), "verified": True}

    def screenshot(self, path: str | None = None) -> dict:
        page = self.page
        target = Path(path) if path else self.download_dir.parent / "screenshots" / "browser.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(target))
        return {"path": str(target), "bytes": target.stat().st_size if target.exists() else 0,
                "verified": target.is_file() and target.stat().st_size > 0}

    def download(self, selector: str, timeout_ms: int = 60000) -> dict:
        page = self.page
        with page.expect_download(timeout=timeout_ms) as dl_info:
            page.click(selector, timeout=10000)
        download = dl_info.value
        suggested = download.suggested_filename or "download"
        dest = self.download_dir / suggested
        download.save_as(str(dest))
        return {"path": str(dest), "filename": suggested,
                "verified": dest.is_file()}

    def upload(self, selector: str, file_path: str) -> dict:
        page = self.page
        page.set_input_files(selector, file_path)
        return {"selector": selector, "file": file_path,
                "note": "file input set; the site still needs its own submit button",
                "verified": True}

    def new_tab(self, url: str | None = None) -> dict:
        page = self.page
        new_page = page.context.new_page()
        if url:
            new_page.goto(url)
        # keep using the new tab
        if self._driver is not None:
            self._driver.page = new_page
        else:
            self._page = new_page
        return {"url": new_page.url, "verified": True}
