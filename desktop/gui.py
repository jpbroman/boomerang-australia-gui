#!/usr/bin/env python3
"""Native GTK4 desktop frontend using the shared protocol core."""

from __future__ import annotations

import argparse
import threading
from pathlib import Path
from typing import Optional

import gi

gi.require_version('Gtk', '4.0')
from gi.repository import GLib, Gtk  # noqa: E402

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import Prompt, Session  # noqa: E402


class DesktopFrontend:
    def __init__(self, app: Gtk.Application) -> None:
        self.app = app
        self.window: Optional[Gtk.Window] = None
        self.status: Optional[Gtk.Label] = None
        self.log_buffer: Optional[Gtk.TextBuffer] = None
        self.log_view: Optional[Gtk.TextView] = None
        self.card_box: Optional[Gtk.FlowBox] = None
        self.entry: Optional[Gtk.Entry] = None
        self._pending: Optional[threading.Event] = None
        self._answer = ''

    def build(self) -> None:
        self.window = Gtk.ApplicationWindow(application=self.app, title='Boomerang Australia')
        self.window.set_default_size(900, 720)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        self.window.set_child(box)

        self.status = Gtk.Label(label='Waiting for the game to start...', xalign=0)
        box.append(self.status)

        log_scroll = Gtk.ScrolledWindow(min_content_height=170, vexpand=True)
        self.log_view = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD)
        self.log_buffer = self.log_view.get_buffer()
        log_scroll.set_child(self.log_view)
        box.append(log_scroll)

        card_scroll = Gtk.ScrolledWindow(min_content_height=220, max_content_height=420)
        self.card_box = Gtk.FlowBox(
            selection_mode=Gtk.SelectionMode.NONE,
            min_children_per_line=1,
            column_spacing=8,
            row_spacing=8,
        )
        card_scroll.set_child(self.card_box)
        box.append(card_scroll)

        bottom = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry = Gtk.Entry(placeholder_text='Or type an answer and press Enter', hexpand=True)
        self.entry.connect('activate', lambda *_: self._choose(self.entry.get_text()))
        send = Gtk.Button(label='Send')
        send.connect('clicked', lambda *_: self._choose(self.entry.get_text()))
        bottom.append(self.entry)
        bottom.append(send)
        box.append(bottom)

        provider = Gtk.CssProvider()
        provider.load_from_data(
            b'.card { min-width: 168px; min-height: 190px; padding: 12px; }'
        )
        Gtk.StyleContext.add_provider_for_display(
            self.window.get_display(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def show(self, text: str) -> None:
        GLib.idle_add(self._append_log, text)

    def ask(self, prompt: Prompt) -> str:
        self._pending = threading.Event()
        self._answer = ''
        GLib.idle_add(self._render_prompt, prompt)
        self._pending.wait()
        return self._answer

    def finished(self, text: str) -> None:
        GLib.idle_add(self._set_status, text)

    def error(self, text: str) -> None:
        GLib.idle_add(self._append_log, f'Boomerang Australia: {text}\n')

    def _append_log(self, text: str) -> bool:
        if self.log_buffer:
            self.log_buffer.insert_at_cursor(text)
        return False

    def _set_status(self, text: str) -> bool:
        if self.status:
            self.status.set_label(text)
        return False

    def _clear_choices(self) -> None:
        if self.card_box:
            for child in list(self.card_box):
                self.card_box.remove(child)

    def _render_prompt(self, prompt: Prompt) -> bool:
        self._clear_choices()
        self._set_status(prompt.title)
        if self.card_box:
            for choice in prompt.choices:
                label = choice.label
                if choice.attributes:
                    details = '\n'.join(
                        f'{key}: {value}' for key, value in choice.attributes.items()
                    )
                    label = f'{choice.id}\n{label}\n{details}'
                else:
                    label = f'{choice.id}\n{label}'
                button = Gtk.Button(label=label)
                button.add_css_class('card')
                button.connect('clicked', lambda *_: self._choose(choice.id))
                self.card_box.append(button)
        return False

    def _choose(self, value: str) -> None:
        if not self._pending:
            return
        self._answer = value
        self._clear_choices()
        self._set_status('Waiting for the game...')
        if self.entry:
            self.entry.set_text('')
        self._pending.set()
        self._pending = None


def main() -> None:
    parser = argparse.ArgumentParser(description='Boomerang Australia desktop GUI')
    parser.add_argument('host', nargs='?', default='127.0.0.1')
    parser.add_argument('--legacy', action='store_true')
    args = parser.parse_args()

    app = Gtk.Application(application_id='se.ltu.boomerang.gui')

    def on_activate(_app: Gtk.Application) -> None:
        frontend = DesktopFrontend(app)
        frontend.build()
        app.add_window(frontend.window)
        frontend.window.present()
        Session(args.host, frontend, 'desktop', not args.legacy).start()

    app.connect('activate', on_activate)
    app.run(None)


if __name__ == '__main__':
    main()
