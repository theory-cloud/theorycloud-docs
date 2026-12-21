#!/usr/bin/env python3
"""A reader for the small YAML subset this repository writes by hand.

The pipeline runs on the Python standard library only, so it cannot import a YAML library.
Rather than pretend to parse YAML, this module parses exactly the subset the repository's own
documents use and refuses everything else with a line number: a mapping of scalars, nested
mappings, lists of scalars, lists of mappings, inline empty and short lists, quoted strings,
booleans and integers, and ``#`` comments.

Refusing what it cannot read is the point. A reader that guessed would turn a contract typo
into a silently different contract.
"""

from __future__ import annotations

from pathlib import Path


class YamlishError(ValueError):
    """The document uses syntax outside the supported subset."""


def _strip_comment(line: str) -> str:
    out: list[str] = []
    quote = ""
    previous = " "
    for char in line:
        if quote:
            out.append(char)
            if char == quote:
                quote = ""
            previous = char
            continue
        if char in "\"'":
            quote = char
            out.append(char)
            previous = char
            continue
        if char == "#" and previous in " \t":
            break
        out.append(char)
        previous = char
    return "".join(out).rstrip()


def _scalar(raw: str, number: int):
    text = raw.strip()
    if text == "":
        return None
    if text in ("[]",):
        return []
    if text in ("{}",):
        return {}
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part, number) for part in inner.split(",")]
    if text[0] in "\"'" and text[-1] == text[0] and len(text) >= 2:
        return text[1:-1]
    if text in ("true", "True"):
        return True
    if text in ("false", "False"):
        return False
    if text in ("null", "Null", "~"):
        return None
    try:
        return int(text)
    except ValueError:
        pass
    return text


class _Line:
    def __init__(self, number: int, indent: int, text: str) -> None:
        self.number = number
        self.indent = indent
        self.text = text


def _lines(source: str) -> list[_Line]:
    out: list[_Line] = []
    for number, raw in enumerate(source.splitlines(), start=1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise YamlishError(f"line {number}: tabs are not used for indentation here")
        stripped = _strip_comment(raw)
        if not stripped.strip():
            continue
        indent = len(stripped) - len(stripped.lstrip(" "))
        out.append(_Line(number, indent, stripped.strip()))
    return out


def _parse(lines: list[_Line], index: int, indent: int):
    """Parse a block whose lines sit at ``indent``. Returns (value, next index)."""
    if index >= len(lines):
        return None, index
    if lines[index].text.startswith("- "):
        return _parse_list(lines, index, indent)
    return _parse_mapping(lines, index, indent)


def _parse_list(lines: list[_Line], index: int, indent: int):
    items: list = []
    while index < len(lines):
        line = lines[index]
        if line.indent < indent:
            break
        if line.indent > indent or not line.text.startswith("- "):
            break
        body = line.text[2:].strip()
        if ": " in body or body.endswith(":"):
            key, _, value = body.partition(":")
            mapping: dict = {}
            if value.strip():
                mapping[key.strip()] = _scalar(value, line.number)
                index += 1
            else:
                value_block, index = _parse(lines, index + 1, line.indent + 2)
                mapping[key.strip()] = value_block
            while index < len(lines) and lines[index].indent > indent and not lines[index].text.startswith("- "):
                extra = lines[index]
                sub_key, _, sub_value = extra.text.partition(":")
                if not sub_value.strip() and index + 1 < len(lines) and lines[index + 1].indent > extra.indent:
                    sub_block, index = _parse(lines, index + 1, lines[index + 1].indent)
                    mapping[sub_key.strip()] = sub_block
                else:
                    mapping[sub_key.strip()] = _scalar(sub_value, extra.number)
                    index += 1
            items.append(mapping)
        else:
            items.append(_scalar(body, line.number))
            index += 1
    return items, index


def _parse_mapping(lines: list[_Line], index: int, indent: int):
    mapping: dict = {}
    while index < len(lines):
        line = lines[index]
        if line.indent < indent:
            break
        if line.indent > indent:
            raise YamlishError(
                f"line {line.number}: unexpected indentation in a mapping: {line.text!r}"
            )
        if line.text.startswith("- "):
            break
        key, separator, value = line.text.partition(":")
        if not separator:
            raise YamlishError(f"line {line.number}: expected 'key: value', found {line.text!r}")
        key = key.strip()
        if key in mapping:
            raise YamlishError(f"line {line.number}: duplicate key {key!r}")
        if value.strip():
            mapping[key] = _scalar(value, line.number)
            index += 1
            continue
        following = lines[index + 1] if index + 1 < len(lines) else None
        if following is None or following.indent <= indent:
            mapping[key] = None
            index += 1
            continue
        mapping[key], index = _parse(lines, index + 1, following.indent)
    return mapping, index


def loads(source: str):
    """Parse the subset. Raises YamlishError on anything outside it."""
    lines = _lines(source)
    if not lines:
        return {}
    value, index = _parse(lines, 0, lines[0].indent)
    if index != len(lines):
        raise YamlishError(f"line {lines[index].number}: trailing content: {lines[index].text!r}")
    return value


def load(path: str | Path):
    return loads(Path(path).read_text(encoding="utf-8"))
