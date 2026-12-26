"""Shared test fakes for AstrBot components and events."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class FakePlain:
    text: str
    type: str = "Plain"


@dataclass
class FakeMusic:
    _type: str = "custom"
    url: str = ""
    audio: str = ""
    title: str = ""
    content: str = ""
    image: str = ""
    type: str = "Music"


@dataclass
class FakeRecord:
    file: str = ""
    type: str = "Record"

    @staticmethod
    def fromBase64(b64_data: str) -> FakeRecord:
        return FakeRecord(file=f"base64://{b64_data}")


@dataclass
class FakeMessageChain:
    chain: list[Any] = field(default_factory=list)
