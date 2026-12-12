from base_api.modules.errors import (
    LoginFailed,
    VideoUnavailable,
    NotFound,
    NetworkError,
    BotDetection,
    ProxyError,
    UnknownNetworkError,
    DownloadFailed,
)

__all__ = [
    "LoginFailed",
    "SignInRequired",
    "NotFound",
    "NetworkError",
    "BotDetection",
    "ProxyError",
    "UnknownNetworkError",
    "DownloadFailed",
]


class SignInRequired(VideoUnavailable):
    """EPorner redirected the selected download to sign-in."""

    def __init__(self):
        super().__init__(
            "EPorner requires sign-in for this download. For 1080p and higher, "
            "connect your EPorner account or choose 720p or lower."
        )
