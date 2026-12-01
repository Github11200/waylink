"""Getting (and keeping) a logged-in Instagram session.

Order of preference:
  1. data/session.json saved from a previous login
  2. IG_SESSIONID from .env
  3. A real (visible) browser window via Playwright, auto-filled with
     IG_USERNAME / IG_PASSWORD, where you can complete 2FA if asked.
"""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
import time
from typing import Callable
from urllib.parse import urlparse

from . import config
from .ig_client import AuthError, IGClient, user_id_from_cookies


def load_saved(path=None, required=("sessionid",)) -> dict | None:
    try:
        sess = json.loads((path or config.SESSION_PATH).read_text())
        return sess if isinstance(sess, dict) and isinstance(sess.get("cookies"), dict) and all(sess["cookies"].get(k) for k in required) else None
    except (OSError, ValueError):
        return None


def save_session(sess: dict, path=None) -> None:
    path = path or config.SESSION_PATH
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as output:
            json.dump(sess, output, indent=2)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def session_from_env() -> dict | None:
    if not config.IG_SESSIONID:
        return None
    cookies = {"sessionid": config.IG_SESSIONID}
    uid = user_id_from_cookies(cookies)
    if uid:
        cookies["ds_user_id"] = uid
    return {"cookies": cookies, "user_agent": None}


async def _dismiss_cookie_banner(page) -> None:
    for label in ("Decline optional cookies", "Only allow essential cookies", "Refuse optional cookies"):
        try:
            btn = page.get_by_role("button", name=label)
            if await btn.count():
                await btn.first.click(timeout=2000)
                return
        except Exception:
            pass


async def browser_login(username: str, password: str, status: Callable[[str], None], *, network="Instagram") -> dict:
    linkedin = network == "LinkedIn"
    origin = "https://www.linkedin.com" if linkedin else "https://www.instagram.com"
    login_url = origin + ("/login" if linkedin else "/accounts/login/")
    required = ("li_at", "JSESSIONID") if linkedin else ("sessionid", "ds_user_id")
    try:
        from playwright.async_api import async_playwright
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("Playwright is not installed (uv sync)") from e

    async with async_playwright() as p:
        kwargs: dict = {"headless": False, "env": config.browser_environment(), "args": ["--disable-blink-features=AutomationControlled"]}
        if config.BROWSER_PATH:
            kwargs["executable_path"] = config.BROWSER_PATH
        try:
            browser = await p.chromium.launch(**kwargs)
        except Exception as e:
            raise RuntimeError(
                f"Couldn't start a browser for login ({e}). Set BROWSER_PATH in .env, "
                "run `uv run playwright install chromium`, then try again."
            ) from e
        try:
            ctx = await browser.new_context(locale="en-US", viewport={"width": 460, "height": 820})
            page = await ctx.new_page()
            status(f"Opening {network} login…")
            await page.goto(login_url, wait_until="domcontentloaded")
            await _dismiss_cookie_banner(page)

            if username and password:
                try:
                    user_in = page.locator('input[name="session_key"]' if linkedin else 'input[name="username"], input[name="email"]').first
                    await user_in.wait_for(timeout=20000)
                    await user_in.fill(username)
                    pw = page.locator('input[name="session_password"]' if linkedin else 'input[name="password"], input[name="pass"]').first
                    await pw.fill(password)
                    await pw.press("Enter")
                    status("Credentials submitted — finish any 2FA / security check in the browser window")
                except Exception:
                    status("Couldn't auto-fill the form — please log in manually in the browser window")
            else:
                status(f"Log in to {network} in the browser window that just opened")

            deadline = time.monotonic() + 300
            cookies: dict = {}
            while time.monotonic() < deadline:
                if not browser.is_connected() or page.is_closed():
                    raise RuntimeError("Login window was closed before login finished")
                cookies = {c["name"]: c["value"] for c in await ctx.cookies(origin)}
                pending_paths = ("/login", "/checkpoint", "/authwall") if linkedin else (
                    "/accounts/", "/challenge", "/checkpoint", "/two_factor",
                )
                challenge = any(part in urlparse(page.url).path for part in pending_paths)
                if all(cookies.get(k) for k in required) and not challenge:
                    break
                if not linkedin and challenge and all(cookies.get(k) for k in required):
                    status("Finish Instagram's prompts (Save info or Not now) and any security checks in the login window")
                await asyncio.sleep(1)
            else:
                raise RuntimeError("Timed out waiting for login (5 minutes)")

            status("Logged in — saving session")
            await asyncio.sleep(2)  # let csrftoken & friends settle
            cookies = {c["name"]: c["value"] for c in await ctx.cookies(origin)}
            ua = await page.evaluate("navigator.userAgent")
            return {"cookies": cookies, "user_agent": ua}
        finally:
            try:
                await browser.close()
            except Exception:
                pass


class SessionManager:
    def __init__(self, *, network="Instagram", client_factory=IGClient, path=None,
                  username=None, password=None, required=("sessionid",), strict=True) -> None:
        self.network = network
        self.client_factory = client_factory
        self.path = path or config.SESSION_PATH
        self.credentials = (config.IG_USERNAME if username is None else username,
                            config.IG_PASSWORD if password is None else password)
        self.required = required
        self.strict = strict
        self._login_task = None
        self.client: IGClient | None = None
        self.username: str | None = None
        self.user_pk: str | None = None
        self.logging_in = False
        self.status = ""
        self.error: str | None = None
        self._lock = asyncio.Lock()

    def info(self) -> dict:
        return {
            "logged_in": self.client is not None,
            "username": self.username,
            "user_pk": self.user_pk,
            "logging_in": self.logging_in,
            "status": self.status,
            "error": self.error,
            "has_credentials": bool(all(self.credentials)),
            "has_sessionid": bool(config.IG_SESSIONID) if self.network == "Instagram" else False,
        }

    def _set_status(self, s: str) -> None:
        self.status = s

    async def _activate(self, sess: dict) -> None:
        client = self.client_factory(sess["cookies"], sess.get("user_agent"))
        try:
            await asyncio.wait_for(client.verify(), timeout=30)
        except AuthError:
            await client.close()
            raise
        except BaseException as exc:
            if self.strict or isinstance(exc, asyncio.CancelledError):
                await client.close()
                raise
            # Couldn't confirm (rate limit, network…) — accept and let the crawl find out.
            pass
        client.message = ""
        if self.client:
            await self.client.close()
        self.client = client
        self.username = getattr(client, "username", None) or sess.get("username")
        self.user_pk = client.user_id
        self.error = None

    async def init(self) -> None:
        async with self._lock:
            if self.client:
                return
            for source, sess in (("saved session", load_saved(self.path, self.required)), ("IG_SESSIONID from .env", session_from_env() if self.network == "Instagram" else None)):
                if not sess:
                    continue
                try:
                    self.status = f"Checking {source}…"
                    await self._activate(sess)
                    self.status = f"Using {source}"
                    if source != "saved session":
                        save_session(sess, self.path)
                    return
                except AuthError as e:
                    self.error = f"{source} was rejected: {e}"
                    if source == "saved session":
                        self.path.unlink(missing_ok=True)
                except Exception as e:
                    self.error = str(e)
            self.status = ""

    async def login(self) -> None:
        if self.logging_in:
            while self.logging_in:
                await asyncio.sleep(0.5)
            return
        self.logging_in = True
        self.error = None
        try:
            async with self._lock:
                sess = await browser_login(*self.credentials, self._set_status, network=self.network)
                await self._activate(sess)
                save_session(sess, self.path)
                self.status = "Logged in"
        except Exception as e:
            self.error = str(e)
            self.status = ""
        finally:
            self.logging_in = False

    def start_login(self) -> None:
        if not self.logging_in and (self._login_task is None or self._login_task.done()):
            self._login_task = asyncio.create_task(self.login())

    async def ensure(self) -> IGClient:
        if self.client:
            return self.client
        await self.init()
        if not self.client:
            await self.login()
        if not self.client:
            raise AuthError(self.error or f"Not logged in to {self.network}")
        return self.client

    def invalidate(self, reason: str) -> None:
        client, self.client = self.client, None
        self.username = None
        self.user_pk = None
        self.error = reason
        self.path.unlink(missing_ok=True)
        if client:
            asyncio.create_task(client.close())

    async def logout(self) -> None:
        await self.close()
        self.invalidate("Logged out")
        self.error = None

    async def close(self) -> None:
        if self._login_task and not self._login_task.done():
            self._login_task.cancel()
            await asyncio.gather(self._login_task, return_exceptions=True)
        if self.client:
            await self.client.close()
