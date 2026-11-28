"""Reusable client session shared by the web bridge and desktop GUI."""

from __future__ import annotations

import threading
from typing import Optional, Protocol

from .frames import Answer, Connection, Finish, Hello, Message, Prompt
from .legacy import parse_legacy_prompt


class Frontend(Protocol):
    """Implemented by any UI that wants to display a game session."""

    def show(self, text: str) -> None: ...

    def ask(self, prompt: Prompt) -> str: ...

    def finished(self, text: str) -> None: ...

    def error(self, text: str) -> None: ...


class Session:
    """Runs the protocol loop on a worker thread and drives a Frontend."""

    def __init__(
        self,
        host: str,
        frontend: Frontend,
        ui_name: str = "core",
        structured: bool = True,
    ) -> None:
        self.host = host
        self.frontend = frontend
        self.ui_name = ui_name
        self.structured = structured
        self._connection: Optional[Connection] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._connection:
            self._connection.close()

    def _run(self) -> None:
        try:
            connection = Connection.connect(self.host)
            self._connection = connection
            if self.structured:
                connection.send("H", Hello(ui=self.ui_name).payload())

            while True:
                frame = connection.receive()
                if self.structured:
                    if frame.kind == "M":
                        self.frontend.show(Message.from_json(frame.text()).text)
                    elif frame.kind == "P":
                        prompt = Prompt.from_json(frame.text())
                        value = self.frontend.ask(prompt)
                        connection.send("A", Answer(prompt.id, value).payload())
                    elif frame.kind == "F":
                        self.frontend.finished(Finish.from_json(frame.text()).text)
                        break
                else:
                    if frame.kind == "M":
                        self.frontend.show(frame.text())
                    elif frame.kind == "Q":
                        prompt = parse_legacy_prompt(frame.text())
                        value = self.frontend.ask(prompt)
                        connection.send("A", value)
                    elif frame.kind == "F":
                        self.frontend.finished("Game finished.")
                        break
        except Exception as error:  # noqa: BLE001 - report any failure to the UI
            reporter = getattr(self.frontend, "error", None)
            if reporter:
                reporter(str(error))
        finally:
            self.stop()
