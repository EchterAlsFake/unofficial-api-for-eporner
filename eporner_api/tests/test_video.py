import pytest
from base_api import BaseCore, DownloadConfigRAW, VideoUnavailable

from ..api import Client, Encoding

@pytest.mark.asyncio
async def test_video(tmp_path):
    url = "https://www.eporner.com/video-cbZ0aKu4v3M/"
    video = await Client().get_video(url, load_html=True, load_api=True)
    assert isinstance(video.title, str) and len(video.title) > 0
    assert isinstance(video.video_id, str) and len(video.video_id) > 0
    assert isinstance(video.keywords, list) and len(video.keywords) > 0
    assert isinstance(video.views, int)
    assert isinstance(video.rate, str) and len(video.rate) > 0
    assert isinstance(video.publish_date, str) and len(video.publish_date) > 0
    assert isinstance(video.length_seconds, int) and video.length_seconds > 0
    assert isinstance(video.length_minutes, str) and len(video.length_minutes) > 0
    assert isinstance(video.embed_url, str) and len(video.embed_url) > 0
    assert isinstance(video.thumbnail, str) and len(video.thumbnail) > 0
    assert isinstance(video.content_url, str) and len(video.content_url) > 0
    assert isinstance(video.rating_value, str) and len(video.rating_value) > 0
    assert isinstance(video.rating_count, str) and len(video.rating_count) > 0

    async for author in video.get_authors():
        assert isinstance(author.name, str)

    config = DownloadConfigRAW(quality="worst", path=tmp_path)

    assert await video.download(config, mode=Encoding.mp4_h264) is True
    with next(tmp_path.glob("*.mp4")).open("rb") as file:
        assert b"ftyp" in file.read(32)


@pytest.mark.asyncio
async def test_guest_download_rejects_login_page(tmp_path):
    url = "https://www.eporner.com/video-IU65uCmKdZF/"
    async with BaseCore() as core:
        video = await Client(core).get_video(url, load_html=True)
        assert video.get_url_by_quality("worst", Encoding.mp4_h264)
        output = tmp_path / "guest.mp4"
        config = DownloadConfigRAW(quality="worst", path=output, no_title=True)

        with pytest.raises(VideoUnavailable, match="requires sign-in"):
            await video.download(config, mode=Encoding.mp4_h264)

        assert not output.exists()
