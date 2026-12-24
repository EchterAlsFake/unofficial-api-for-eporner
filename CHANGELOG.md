# 3.2.0 — 2026-12-24

- Read the uploader name alongside the author link on listing cards. A missing uploader can still be loaded from the video page.
- Update regression coverage for filtered profile pages, search query escaping, and relative video links.
- Requires `eaf-base-api>=5.1.0`.

# 3.1.0 — 2026-12-12

- Connect a signed-in EPorner session with `Client.get_account(cookies)` to read subscriptions, Watch Later, favorite videos, watch history and playlists.
- Browse playlist videos and creator uploads with `Playlist.videos()` and `User.videos()`.
- Use the site's signed-in MP4 download link for 1080p and higher. Guest login redirects raise `SignInRequired` before writing a file.
- Accept `Encoding.av1` when selecting an AV1 download.

# 3.0.1 — 2026-11-30

- Follow the canonical URL when a profile alias redirects, including when starting on a later page.
- Read channel videos from the channel listing and follow its numbered pages.
- Reject sign-in pages and other HTML responses before writing an MP4.
- Require eaf-base-api 4.3.1 for canonical pagination offsets.

# 3.0.0

Release 3.0.0

Update pagination handling, validation, and documentation.

Changes since v2.5.4:

```text
README.md                     |  16 +++++-
 eporner_api/api.py            | 128 ++++++++++++++++++++++++++++--------------
 eporner_api/modules/consts.py |   5 +-
 pyproject.toml                |   4 +-
 4 files changed, 106 insertions(+), 47 deletions(-)
```

# Changelog

## 2.5.4 - 2026-11-14

- Retain scene actor names and URLs together for metadata export without extra profile requests.

## 2.5.3 — 2026-10-27

- Fix search pagination so later pages no longer repeat page one. Search queries now preserve reserved characters and Unicode.
- Correct IDs, embed links, keywords, thumbnails and duration types returned by listing parsers.
- Choose a download quality from the requested codec, and handle absolute download URLs correctly.
- Accept more JSON-LD shapes and optional metadata without crashing.
- Recognize German and French profile statistics, localized video paths and missing channels that return HTTP 200.
- Close CLI sessions reliably and report unsuccessful downloads as errors.
- Use the published `eaf-base-api>=4.2.5` dependency.

