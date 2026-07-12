from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class Fetcher(Protocol):
    def fetch(self, url: str) -> str: ...


@dataclass(slots=True)
class HttpFetcher:
    user_agent: str = "gpters-case-dashboard/0.1"
    timeout: int = 20

    def fetch(self, url: str) -> str:
        request = Request(url, headers={"User-Agent": self.user_agent, "Accept": "text/html,application/xhtml+xml"})
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = response.read()
                charset = response.headers.get_content_charset() or "utf-8"
                return body.decode(charset, errors="replace")
        except (HTTPError, URLError) as exc:  # pragma: no cover - network errors vary
            raise RuntimeError(f"failed to fetch {url}: {exc}") from exc


@dataclass(slots=True)
class StaticFetcher:
    pages: dict[str, str]

    def fetch(self, url: str) -> str:
        if url not in self.pages:
            raise KeyError(f"missing fixture for {url}")
        return self.pages[url]


@dataclass(slots=True)
class FileFetcher:
    base_path: Path

    def fetch(self, url: str) -> str:
        path = self.base_path / url
        return path.read_text(encoding="utf-8")
