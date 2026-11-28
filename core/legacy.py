"""Fallback parser for the original human-readable Q prompts."""

from __future__ import annotations

import re

from .frames import Choice, Prompt

_CARD_LINE = re.compile(r"^\s{2}\[([^\]]+)\]\s+(.*)$")
_NUMBER_LINE = re.compile(r"^\s{2}(\d+)\)\s+(.*)$")


def parse_legacy_prompt(text: str) -> Prompt:
    """Convert an old-style Q payload into a structured Prompt."""
    lines = text.splitlines()
    title = next((line.strip() for line in lines if line.strip()), "Choose an answer.")

    if "Type a card letter or symbol:" in text:
        mode = "cards"
    elif "Type a number:" in text:
        mode = "buttons"
    else:
        mode = "text"

    choices = []
    for line in lines:
        if mode == "cards":
            match = _CARD_LINE.match(line)
            if not match:
                continue
            site, rest = match.group(1), match.group(2)
            label = rest
            attributes = {}
            head, separator, detail = rest.partition(", ")
            number_match = re.search(r"\s+\((\d+)\)$", head)
            if number_match:
                label = head[: number_match.start()]
                attributes["Number"] = number_match.group(1)
            if separator:
                keys = ["Region", "Collection", "Animal", "Activity"]
                for key, value in zip(keys, detail.split(" | ")):
                    attributes[key] = value
            choices.append(Choice(site, label, attributes))
        elif mode == "buttons":
            match = _NUMBER_LINE.match(line)
            if not match:
                continue
            identifier, rest = match.group(1), match.group(2)
            label = rest
            attributes = {}
            points_match = re.search(r",\s+(\d+)\s+points$", rest)
            if points_match:
                label = rest[: points_match.start()]
                attributes["Points"] = points_match.group(1)
            choices.append(Choice(identifier, label, attributes))

    return Prompt("legacy", title, mode, choices)
