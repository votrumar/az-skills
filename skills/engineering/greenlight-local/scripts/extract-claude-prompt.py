#!/usr/bin/env python3
"""
Extract the review prompt from .github/workflows/claude.yml so the local
greenlight loop can mirror what the Claude GitHub Action would say on a PR.

Looks for, in order:
  1. A step using anthropics/claude-code-action whose `with:` block contains a
     `prompt:` (or `direct_prompt:` for older versions).
  2. Any step env var named CLAUDE_PROMPT / REVIEW_PROMPT / PROMPT.
  3. The largest multi-line literal string in the file (last-resort fallback).

Emits the prompt text to stdout. Exits non-zero with a message on stderr if
nothing usable is found.

Pure-stdlib YAML-ish parser — does not require PyYAML. Handles the block
scalar forms ``|``, ``|-``, ``>``, ``>-`` and double-quoted single-line values.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Iterator


BLOCK_SCALAR_RE = re.compile(r"^(\s*)([A-Za-z_][\w-]*)\s*:\s*([|>])([-+])?\s*$")
INLINE_KV_RE = re.compile(r'^(\s*)([A-Za-z_][\w-]*)\s*:\s*(.*)$')
PROMPT_KEYS = {"prompt", "direct_prompt"}
ENV_PROMPT_KEYS = {"CLAUDE_PROMPT", "REVIEW_PROMPT", "PROMPT"}


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
        inner = value[1:-1]
        if value[0] == '"':
            inner = inner.encode("utf-8").decode("unicode_escape")
        return inner
    return value


def _read_block_scalar(lines: list[str], start: int, indent: int) -> tuple[str, int]:
    """Read a YAML block scalar starting at index `start`. Returns (text, next_index)."""
    body: list[str] = []
    i = start
    block_indent: int | None = None
    while i < len(lines):
        raw = lines[i]
        stripped = raw.rstrip("\n")
        if stripped.strip() == "":
            body.append("")
            i += 1
            continue
        leading = len(stripped) - len(stripped.lstrip(" "))
        if leading <= indent:
            break
        if block_indent is None:
            block_indent = leading
        body.append(stripped[block_indent:])
        i += 1
    return "\n".join(body).rstrip("\n"), i


def _iter_scalars(text: str) -> Iterator[tuple[str, str, int]]:
    """Yield (key, value, indent) for each scalar assignment in the YAML-ish text."""
    lines = text.splitlines(keepends=False)
    i = 0
    while i < len(lines):
        line = lines[i]
        bs = BLOCK_SCALAR_RE.match(line)
        if bs:
            indent = len(bs.group(1))
            key = bs.group(2)
            value, next_i = _read_block_scalar(lines, i + 1, indent)
            yield key, value, indent
            i = next_i
            continue
        kv = INLINE_KV_RE.match(line)
        if kv:
            indent = len(kv.group(1))
            key = kv.group(2)
            raw_value = kv.group(3).strip()
            if raw_value and not raw_value.startswith("#"):
                yield key, _strip_quotes(raw_value), indent
        i += 1


def find_prompt(workflow_path: Path) -> str | None:
    text = workflow_path.read_text(encoding="utf-8")
    candidates: list[tuple[int, str]] = []
    for key, value, _indent in _iter_scalars(text):
        if key in PROMPT_KEYS and value:
            candidates.append((len(value), value))
        elif key in ENV_PROMPT_KEYS and value:
            candidates.append((len(value), value))
    if candidates:
        candidates.sort(reverse=True)
        return candidates[0][1]
    longest_block: str | None = None
    longest_len = 0
    for _key, value, _indent in _iter_scalars(text):
        if "\n" in value and len(value) > longest_len:
            longest_block = value
            longest_len = len(value)
    return longest_block


def default_workflow_path() -> Path:
    return Path(os.environ.get("GREENLIGHT_LOCAL_WORKFLOW", ".github/workflows/claude.yml"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Path to claude.yml (default: .github/workflows/claude.yml in CWD)",
    )
    args = parser.parse_args()
    workflow = Path(args.path) if args.path else default_workflow_path()
    if not workflow.is_file():
        print(f"workflow not found: {workflow}", file=sys.stderr)
        return 2
    prompt = find_prompt(workflow)
    if not prompt:
        print(f"no prompt found in {workflow}", file=sys.stderr)
        return 3
    sys.stdout.write(prompt)
    if not prompt.endswith("\n"):
        sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
