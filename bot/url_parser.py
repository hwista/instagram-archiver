import re

_URL_PATTERN = re.compile(r"https?://[^\s]+")

_PLATFORM_PATTERNS = [
    ("instagram", re.compile(
        r"https?://(?:www\.)?instagram\.com/(p|reel|reels)/[\w-]+"
    )),
    ("threads", re.compile(
        r"https?://(?:www\.)?threads\.(?:net|com)/(?:@[\w.]+/post|t)/[\w-]+"
    )),
    ("youtube", re.compile(
        r"https?://(?:www\.)?(?:youtube\.com/(?:watch|shorts|live)|youtu\.be/)\S+"
    )),
    ("linkedin", re.compile(
        r"https?://(?:www\.)?linkedin\.com/(?:posts|pulse|feed/update)\S+"
    )),
]


def detect_platform(url: str) -> str:
    """URL의 플랫폼 판별. 매칭 없으면 'web' 반환."""
    for platform, pattern in _PLATFORM_PATTERNS:
        if pattern.match(url):
            return platform
    return "web"


def extract_urls(text: str) -> list[str]:
    return _URL_PATTERN.findall(text)
