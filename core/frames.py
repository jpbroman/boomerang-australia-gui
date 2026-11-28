"""Wire frames and structured payload types for protocol v1."""

from __future__ import annotations

import json
import socket
from dataclasses import dataclass, field
from typing import Dict, List, Optional

PORT = 2048
MAX_FRAME = 65536
VERSION = 1


@dataclass(frozen=True)
class Frame:
    kind: str
    payload: bytes

    def text(self) -> str:
        return self.payload.decode("utf-8", errors="replace")


def encode_frame(kind: str, payload: str | bytes) -> bytes:
    if isinstance(payload, str):
        data = payload.encode("utf-8")
    else:
        data = payload
    if len(kind) != 1 or not kind.isascii():
        raise ValueError("frame type must be one ASCII character")
    if len(data) > MAX_FRAME:
        raise ValueError("frame payload too large")
    return f"{kind}{len(data)}\n".encode("ascii") + data


class FrameReader:
    """Incremental parser for the length-prefixed frame stream."""

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed(self, data: bytes) -> None:
        self._buffer.extend(data)

    def next_frame(self) -> Optional[Frame]:
        newline = self._buffer.find(b"\n")
        if newline < 0:
            return None
        header = bytes(self._buffer[:newline]).decode("ascii", errors="replace")
        if len(header) < 2 or len(header) > 7:
            raise ValueError("invalid frame header")
        kind = header[0]
        try:
            length = int(header[1:])
        except ValueError as exc:
            raise ValueError("invalid frame length") from exc
        if length < 0 or length > MAX_FRAME:
            raise ValueError("frame length out of range")
        total = newline + 1 + length
        if len(self._buffer) < total:
            return None
        payload = bytes(self._buffer[newline + 1 : total])
        del self._buffer[:total]
        return Frame(kind, payload)


class Connection:
    """A socket plus its incremental frame reader."""

    def __init__(self, sock: socket.socket) -> None:
        self.socket = sock
        self.reader = FrameReader()

    @classmethod
    def connect(cls, host: str, port: int = PORT) -> "Connection":
        return cls(socket.create_connection((host, port)))

    def send(self, kind: str, payload: str | bytes) -> None:
        self.socket.sendall(encode_frame(kind, payload))

    def receive(self) -> Frame:
        while True:
            frame = self.reader.next_frame()
            if frame is not None:
                return frame
            data = self.socket.recv(4096)
            if not data:
                raise ConnectionError("Connection closed before the game ended.")
            self.reader.feed(data)

    def close(self) -> None:
        try:
            self.socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.socket.close()


@dataclass
class Hello:
    v: int = VERSION
    structured: bool = True
    ui: str = "core"

    def payload(self) -> str:
        return json.dumps(
            {"v": self.v, "structured": self.structured, "ui": self.ui},
            separators=(",", ":"),
        )


@dataclass
class Choice:
    id: str
    label: str
    attributes: Dict[str, str] = field(default_factory=dict)

    def payload(self) -> dict:
        return {"id": self.id, "label": self.label, "attributes": dict(self.attributes)}


@dataclass
class Prompt:
    id: str
    title: str
    mode: str
    choices: List[Choice] = field(default_factory=list)
    allow_text: bool = True

    def payload(self) -> str:
        return json.dumps(
            {
                "kind": "prompt",
                "id": self.id,
                "title": self.title,
                "mode": self.mode,
                "choices": [choice.payload() for choice in self.choices],
                "allowText": self.allow_text,
            },
            separators=(",", ":"),
        )

    @classmethod
    def from_json(cls, text: str) -> "Prompt":
        data = json.loads(text)
        return cls(
            id=str(data["id"]),
            title=str(data.get("title", "")),
            mode=str(data.get("mode", "text")),
            choices=[
                Choice(
                    id=str(choice["id"]),
                    label=str(choice.get("label", choice["id"])),
                    attributes={
                        str(key): str(value)
                        for key, value in dict(choice.get("attributes", {})).items()
                    },
                )
                for choice in data.get("choices", [])
            ],
            allow_text=bool(data.get("allowText", True)),
        )


@dataclass
class Message:
    text: str

    def payload(self) -> str:
        return json.dumps({"kind": "message", "text": self.text}, separators=(",", ":"))

    @classmethod
    def from_json(cls, text: str) -> "Message":
        return cls(str(json.loads(text).get("text", "")))


@dataclass
class Finish:
    text: str = "Game finished."

    def payload(self) -> str:
        return json.dumps({"kind": "finish", "text": self.text}, separators=(",", ":"))

    @classmethod
    def from_json(cls, text: str) -> "Finish":
        return cls(str(json.loads(text).get("text", "")))


@dataclass
class Answer:
    id: str
    value: str

    def payload(self) -> str:
        return json.dumps({"id": self.id, "value": self.value}, separators=(",", ":"))
