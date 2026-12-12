"""Opt in with EPORNER_TEST_BRAVE=1 to compare the API against your live account."""

import asyncio
import os
from urllib.parse import urljoin

import pytest
from base_api import BaseCore, DownloadConfigRAW, LoginFailed, make_iterator_config
from selectolax.lexbor import LexborHTMLParser

from eporner_api import Channel, Client, Playlist, Pornstar, User, Video, errors
from eporner_api.modules.consts import ROOT_URL
from eporner_api.modules.locals import Encoding

VIDEO = ROOT_URL + "video-KgCJENntBMH/"
pytestmark = pytest.mark.asyncio


@pytest.fixture
def cookies():
    if os.environ.get("EPORNER_TEST_BRAVE") != "1":
        pytest.skip("Set EPORNER_TEST_BRAVE=1 to use the signed-in EPorner session in Brave.")
    import browser_cookie3
    return browser_cookie3.brave(domain_name="eporner.com")


async def page(core, cookies, url):
    response = await core.session.get(url, cookies=cookies, discard_cookies=True)
    response.raise_for_status()
    parser = LexborHTMLParser(response.content)
    assert parser.css_first('a[href="/logout/"]') is not None
    return parser


LISTS = [
    ("watch-later", "get_watch_later", ".streamevents .mbtit a", Video),
    ("watched-videos", "get_history", ".streamevents .mbtit a", Video),
    ("favourite-videos", "get_favorites", ".streamevents .mbtit a", Video),
    ("playlists", "get_playlists", ".mbplaylist > a", Playlist),
    ("my/subscriptions", "get_subscriptions", ".pf-subs-main a", (User, Channel, Pornstar)),
]


async def test_live_lists(cookies):
    async with BaseCore() as core:
        account = Client(core).get_account(cookies)
        home = await page(core, cookies, ROOT_URL)
        for tab, method, selector, model in LISTS:
            await asyncio.sleep(1)
            menu = home.css_first(f'#ep-account-panel a[href$="/{tab}/"]')
            listing = await page(core, cookies, urljoin(ROOT_URL, menu.attributes["href"]))
            expected = [urljoin(ROOT_URL, node.attributes["href"]) for node in listing.css(selector)]
            stream = getattr(account, method)
            items = [result.unwrap() async for result in stream()]
            assert all(isinstance(item, model) for item in items)
            assert [item.url for item in items] == expected
            if not listing.css_first(".nmnext"):
                assert not [r.unwrap() async for r in stream(start_page=2)]
            assert not core.session.cookies
            if model is Playlist and items:
                playlist = items[0]
                direct = await page(core, cookies, playlist.url)
                videos = [r.unwrap() async for r in playlist.videos()]
                assert all(isinstance(v, Video) for v in videos)
                assert [v.url for v in videos] == [
                    urljoin(ROOT_URL, a.attributes["href"]) for a in direct.css(".streamevents .mbtit a")
                ]


async def test_live_subscribed_uploads(cookies):
    options = make_iterator_config(load_specific_sources=())
    async with BaseCore() as core:
        client = Client(core)
        account = client.get_account(cookies)
        await account.verify_session()
        creators = [r.unwrap() async for r in account.get_subscriptions(pages="all")]
        for creator in creators:
            assert creator.name
            if isinstance(creator, User):
                creator = await client.get_user(creator.url)
            first = [r.unwrap() async for r in creator.videos(iterator_config=options)]
            assert all(isinstance(v, Video) for v in first)
            if isinstance(creator, User):
                direct = LexborHTMLParser(await core.fetch_text(creator.url + "uploaded-videos/"))
                assert [v.url for v in first] == [
                    urljoin(ROOT_URL, a.attributes["href"]) for a in direct.css(".streamevents .mbtit a")
                ]
                if direct.css_first(".nmnext"):
                    second = [r.unwrap() async for r in creator.videos(start_page=2, iterator_config=options)]
                    assert second and second[0].url != first[0].url


async def test_live_session_lifecycle(cookies):
    async with BaseCore() as core:
        client = Client(core)
        account = client.get_account(cookies)
        values = {cookie.name: cookie.value for cookie in account.copy_session_cookies()}
        account.clear_session()
        with pytest.raises(LoginFailed):
            await account.verify_session()
        await client.get_account(values).verify_session()
        assert not core.session.cookies


async def test_live_signed_out(tmp_path):
    async with BaseCore() as core:
        client = Client(core)
        video = await client.get_video(VIDEO, load_html=True, load_api=False)
        assert "1080p" in video.video_qualities()
        output = tmp_path / "guest.mp4"
        with pytest.raises(errors.SignInRequired, match="1080p"):
            await video.download(DownloadConfigRAW(quality=1080, path=output, no_title=True), mode="h264")
        assert not output.exists()
        with pytest.raises(LoginFailed):
            await client.get_account({"platform": "pc"}).verify_session()


async def test_live_1080p(cookies, tmp_path):
    async with BaseCore() as core:
        client = Client(core)
        client.get_account(cookies)
        video = await client.get_video(VIDEO, load_html=True, load_api=False)
        assert "1080p" in video.video_qualities()
        output = tmp_path / "signed-in.mp4"
        config = DownloadConfigRAW(quality=1080, path=output, no_title=True, callback=lambda *_: None)
        before = {(c.domain, c.name, c.value) for c in core.session.cookies.jar}
        assert await video.download(config, mode=Encoding.mp4_h264)
        with output.open("rb") as file:
            assert file.read(8)[4:] == b"ftyp"
        unchanged = before == {(c.domain, c.name, c.value) for c in core.session.cookies.jar}
        assert unchanged
