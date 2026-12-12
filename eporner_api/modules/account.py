"""EPorner account pages and the site's signed-in MP4 download handoff."""

import re
from collections.abc import Mapping
from copy import copy
from http.cookiejar import CookieJar
from urllib.parse import urljoin, urlsplit

from base_api import BaseCore, LoginFailed
from base_api.modules.errors import DownloadFailed, HTTPStatusError
from base_api.modules.raw_download import download_raw
from base_api.modules.urls import FetchedText
from curl_cffi.requests import Cookies
from selectolax.lexbor import LexborHTMLParser

from .consts import ROOT_URL, extract_video_cards
from .errors import SignInRequired

SessionCookies = CookieJar | Mapping[str, str]
_ACCOUNT_PAGE = re.compile(
    r"/profile/[^/]+/(?:my/subscriptions|watch-later|favourite-videos|watched-videos|"
    r"playlists|playlist/[^/]+/[^/]+)/(?:[0-9]+/)?"
)


def _site_url(url: str) -> bool:
    parts = urlsplit(url)
    return (parts.scheme, parts.netloc) == ("https", "www.eporner.com")


class AccountReader:
    """Keep cookies off the shared core, public metadata requests and CDN transfers."""

    def __init__(self, core: BaseCore, cookies: SessionCookies):
        self._core = core
        self._cookies = Cookies()
        if isinstance(cookies, CookieJar):
            for cookie in cookies:
                if cookie.domain.lstrip(".").lower() in {"www.eporner.com", "eporner.com"} and not cookie.is_expired():
                    scoped = copy(cookie)
                    scoped.secure = True
                    self._cookies.jar.set_cookie(scoped)
        elif isinstance(cookies, Mapping):
            for name, value in cookies.items():
                self._cookies.set(name, value, domain="www.eporner.com", secure=True)
        if not self._cookies:
            raise LoginFailed("Supply EPorner cookies from a signed-in session.")

    def copy_cookies(self) -> CookieJar:
        jar = CookieJar()
        for cookie in self._cookies.jar:
            jar.set_cookie(copy(cookie))
        return jar

    def clear_cookies(self) -> None:
        self._cookies.clear()

    def __getattr__(self, name):
        return getattr(self._core, name)

    async def _request(self, method, url, **kwargs):
        if not _site_url(url):
            raise ValueError("Unexpected EPorner account host.")
        if not self._cookies:
            raise LoginFailed("The EPorner session was cleared.")
        self._core.initialize_session()
        await self._core.enforce_delay()
        session = self._core.session
        assert session is not None
        response = await session.request(
            method, url, cookies=self._cookies, discard_cookies=True, allow_redirects=False, **kwargs
        )
        if response.status_code == 401:
            raise LoginFailed("Sign in to EPorner again.")
        if response.status_code >= 400:
            raise HTTPStatusError("EPorner rejected the request.", response.status_code, url)
        return response

    async def profile_url(self) -> str:
        response = await self._request("GET", ROOT_URL)
        parser = LexborHTMLParser(response.content)
        require_login(parser)
        node = parser.css_first('#ep-account-panel a[href^="/profile/"]')
        path = node.attributes["href"] if node else ""
        if not re.fullmatch(r"/profile/[^/]+/", path):
            raise ValueError("EPorner did not return the signed-in profile.")
        return urljoin(ROOT_URL, path)

    async def fetch_text(self, url: str, *, method: str = "GET") -> str:
        if not (_site_url(url) and _ACCOUNT_PAGE.fullmatch(urlsplit(url).path)):
            return await self._core.fetch_text(url, method=method)
        if method != "GET":
            raise ValueError("EPorner account listings require GET.")
        response = await self._request(method, url)
        if response.status_code in range(300, 400):
            if urlsplit(response.headers.get("Location", "")).path.startswith("/login"):
                raise LoginFailed("Sign in to EPorner again.")
            raise ValueError("Unexpected redirect from the EPorner account page.")
        return FetchedText(response.text, url=response.url)

    async def download(self, core, url: str, configuration) -> bool:
        if urlsplit(url).query or not re.fullmatch(r"/dload/[A-Za-z0-9]+/\d+/[\w.-]+\.mp4", urlsplit(url).path):
            raise DownloadFailed("Unexpected EPorner download path.")
        response = await self._request("HEAD", url, timeout=configuration.read_timeout)
        location = urljoin(url, response.headers.get("Location", ""))
        target = urlsplit(location)
        if target.path.startswith("/login"):
            raise SignInRequired()
        if (response.status_code not in {301, 302, 303, 307, 308} or target.scheme != "https"
                or not target.netloc.endswith(".eporner.com") or target.username is not None):
            raise DownloadFailed("EPorner did not return a media server link.")
        core.initialize_session()
        head = await core.session.head(location, timeout=configuration.read_timeout,
                                       headers={"Accept-Encoding": "identity"}, discard_cookies=True, allow_redirects=False)
        if head.status_code != 200 or not head.headers.get("Content-Type", "").lower().startswith(
            ("video/mp4", "application/octet-stream")
        ):
            raise DownloadFailed("EPorner did not provide an MP4 file.")
        # Keep the stable /dload/ URL as the resume key. The short-lived CDN
        # address is only used by the RAW downloader after its metadata check.
        return await download_raw(_MediaTransfer(core, head), url, configuration)


class _MediaTransfer:
    """Provide the validated HEAD response and ordinary cookie-free media requests."""

    def __init__(self, core, head):
        self.logger = core.logger
        self._head = head
        self.session = self
        self._session = core.session
        self.initialize_session = core.initialize_session

    async def request(self, method, url, **kwargs):
        return await self._session.request(method, url, discard_cookies=True, **kwargs)

    async def head(self, url, **kwargs):
        return self._head


def require_login(parser: LexborHTMLParser) -> None:
    if parser.css_first('#ep-account-panel a[href="/logout/"]') is None:
        raise LoginFailed("EPorner did not recognize the session. Refresh your sign-in cookies.")


def _listing(content: str, selector: str, *, private: bool = True):
    parser = LexborHTMLParser(content)
    if private:
        require_login(parser)
    listing = parser.css_first(selector)
    if listing is None:
        if parser.css_first(".profilemain .pf-empty") is not None:
            return None
        raise ValueError("Expected EPorner profile listing missing.")
    return listing


def video_rows(content: str, *, private: bool = True):
    listing = _listing(content, ".profilemain .streamevents", private=private)
    return extract_video_cards(listing, ROOT_URL) if listing is not None else []


def playlist_rows(content: str):
    listing = _listing(content, ".profilemain .streamevents")
    if listing is None:
        return
    for card in listing.css(".mbplaylist"):
        link = card.css_first("a[href]")
        name = card.css_first(".mbtitphoto2")
        count = card.css_first(".mbphoto2_playlistico")
        image = card.css_first("img")
        url = urljoin(ROOT_URL, link.attributes["href"]) if link else ""
        if not _site_url(url) or not re.fullmatch(r"/profile/[^/]+/playlist/[^/]+/[^/]+/", urlsplit(url).path):
            raise ValueError("Unexpected EPorner playlist URL.")
        amount = count.text(strip=True).replace(",", "") if count else ""
        yield {
            "url": url,
            "name": name.text(strip=True) if name else link.text(strip=True),
            "video_count": int(amount) if amount.isdecimal() else None,
            "thumbnail": image.attributes.get("data-src") or image.attributes.get("src") if image else None,
        }


def subscription_rows(content: str):
    listing = _listing(content, ".profilemain .pf-subs")
    if listing is None:
        return
    for link in listing.css(".pf-subs-row a.pf-sname[href]"):
        url = urljoin(ROOT_URL, link.attributes["href"])
        if not _site_url(url) or not re.fullmatch(r"/(?:profile|channel|pornstar)/[^/]+/", urlsplit(url).path):
            raise ValueError("Unexpected EPorner subscription URL.")
        yield {"url": url, "name": link.text(strip=True)}
