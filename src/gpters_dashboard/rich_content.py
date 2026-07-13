from __future__ import annotations

from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

_ALLOWED_TAGS = {
    'a', 'blockquote', 'br', 'code', 'em', 'figcaption', 'figure', 'h2', 'h3', 'h4',
    'hr', 'img', 'li', 'ol', 'p', 'pre', 'strong', 'table', 'tbody', 'td', 'th',
    'thead', 'tr', 'ul',
}
_VOID_TAGS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
_SKIP_CONTENT_TAGS = {'button', 'iframe', 'label', 'noscript', 'script', 'style', 'svg', 'template'}
_MAX_HTML_BYTES = 12 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class RichArticle:
    html: str
    image_count: int


def _safe_remote_url(value: str, base_url: str, *, allow_mailto: bool = False) -> str | None:
    if not value:
        return None
    absolute = urljoin(base_url, value.strip())
    parsed = urlparse(absolute)
    allowed = {'http', 'https'} | ({'mailto'} if allow_mailto else set())
    if parsed.scheme.lower() not in allowed:
        return None
    return absolute


class _GptersArticleSanitizer(HTMLParser):
    def __init__(self, source_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.source_url = source_url
        self.parts: list[str] = []
        self.capture = False
        self.capture_depth = 0
        self.skip_depth = 0
        self.found = False
        self.image_count = 0

    @staticmethod
    def _is_article_root(tag: str, attrs: list[tuple[str, str | None]]) -> bool:
        if tag != 'article':
            return False
        classes = dict(attrs).get('class') or ''
        return 'prose' in classes.split()

    def _attributes(self, tag: str, attrs: list[tuple[str, str | None]]) -> str:
        values = {name.lower(): value or '' for name, value in attrs}
        safe: list[tuple[str, str]] = []
        if tag == 'a':
            href = _safe_remote_url(values.get('href', ''), self.source_url, allow_mailto=True)
            if href:
                safe.extend([('href', href), ('target', '_blank'), ('rel', 'noreferrer noopener')])
        elif tag == 'img':
            src = _safe_remote_url(values.get('src', ''), self.source_url)
            if not src:
                return ''
            safe.extend([
                ('src', src),
                ('alt', values.get('alt', '')),
                ('loading', 'lazy'),
                ('decoding', 'async'),
            ])
            for name in ('width', 'height'):
                value = values.get(name, '')
                if value.isdigit():
                    safe.append((name, value))
        return ''.join(f' {name}="{escape(value, quote=True)}"' for name, value in safe)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if not self.capture:
            if self._is_article_root(tag, attrs):
                self.capture = True
                self.capture_depth = 1
                self.found = True
            return

        if tag not in _VOID_TAGS:
            self.capture_depth += 1
        if self.skip_depth:
            if tag not in _VOID_TAGS:
                self.skip_depth += 1
            return
        if tag in _SKIP_CONTENT_TAGS:
            if tag not in _VOID_TAGS:
                self.skip_depth = 1
            return
        if tag not in _ALLOWED_TAGS:
            return

        attributes = self._attributes(tag, attrs)
        if tag == 'img' and not attributes:
            return
        if tag == 'img':
            self.image_count += 1
        self.parts.append(f'<{tag}{attributes}>')

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not self.capture or self.skip_depth:
            return
        tag = tag.lower()
        if tag not in _ALLOWED_TAGS:
            return
        attributes = self._attributes(tag, attrs)
        if tag == 'img' and not attributes:
            return
        if tag == 'img':
            self.image_count += 1
        self.parts.append(f'<{tag}{attributes}>')

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if not self.capture:
            return
        if self.skip_depth:
            self.skip_depth -= 1
            self.capture_depth = max(1, self.capture_depth - 1)
            return
        if tag == 'article' and self.capture_depth == 1:
            self.capture = False
            self.capture_depth = 0
            return
        if tag in _ALLOWED_TAGS and tag not in _VOID_TAGS:
            self.parts.append(f'</{tag}>')
        self.capture_depth = max(1, self.capture_depth - 1)

    def handle_data(self, data: str) -> None:
        if self.capture and not self.skip_depth and data:
            self.parts.append(escape(data))


def extract_rich_article(html: str, source_url: str) -> RichArticle:
    parser = _GptersArticleSanitizer(source_url)
    parser.feed(html)
    parser.close()
    if not parser.found:
        raise ValueError('could not find article.prose in gpters detail page')
    content = ''.join(parser.parts).strip()
    if not content:
        raise ValueError('gpters detail article was empty')
    return RichArticle(html=content, image_count=parser.image_count)


def fetch_rich_article(source_url: str, *, user_agent: str, timeout: int = 20) -> RichArticle:
    parsed = urlparse(source_url)
    hostname = (parsed.hostname or '').lower()
    if parsed.scheme != 'https' or not (hostname == 'gpters.org' or hostname.endswith('.gpters.org')):
        raise ValueError('rich article source must be an https gpters.org URL')

    request = Request(source_url, headers={'User-Agent': user_agent})
    with urlopen(request, timeout=timeout) as response:
        raw = response.read(_MAX_HTML_BYTES + 1)
    if len(raw) > _MAX_HTML_BYTES:
        raise ValueError('gpters detail page exceeded the rich article size limit')
    return extract_rich_article(raw.decode('utf-8', errors='replace'), source_url=source_url)
