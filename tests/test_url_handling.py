"""Offline regressions for URL identity, pagination and listing contracts."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from base_api.modules.config import RuntimeConfig

from eporner_api import api


def listing(video_id):
    return f'''<div id="vidresults"><div class="mb" data-id="{video_id}">
        <p class="mbtit"><a href="/video-{video_id}/title/">Example</a></p>
        </div></div>'''


class UrlHandlingTests(unittest.IsolatedAsyncioTestCase):
    async def test_filtered_profile_fetches_two_distinct_pages(self):
        fetch = AsyncMock(side_effect=[
            listing("AbC123") + '<a href="/pornstar/Example/2/?quality=hd">2</a>',
            listing("Def456"),
        ])
        core = SimpleNamespace(configuration=RuntimeConfig(), fetch_text=fetch)
        media = api.Pornstar(url="https://de.eporner.com/pornstar/Example/4/?quality=hd&page=9#videos", core=core)
        config = api.make_iterator_config(load_specific_sources=())
        ids = [row.unwrap().video_id async for row in media.videos(pages=2, iterator_config=config)]
        self.assertEqual(ids, ["AbC123", "Def456"])
        self.assertEqual(
            [call.args[0] for call in fetch.await_args_list],
            [
                "https://de.eporner.com/pornstar/Example/?quality=hd",
                "https://de.eporner.com/pornstar/Example/2/?quality=hd",
            ],
        )

    def test_listing_resolves_relative_links_once(self):
        rows = api.extractor(listing("AbC123"), base_url="https://de.eporner.com")
        self.assertEqual(rows[0]["url"], "https://de.eporner.com/video-AbC123/title/")

    def test_embed_id_does_not_include_query(self):
        video = api.Video(url="https://de.eporner.com/embed/AbC123/?utm_source=share", core=object())
        self.assertEqual(video.video_id, "AbC123")
        self.assertEqual(video.url, "https://de.eporner.com/video-AbC123/?utm_source=share")


if __name__ == "__main__":
    unittest.main()
