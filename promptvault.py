#!/usr/bin/env python3
"""promptvault - keep your prompts in one searchable place, and copy them fast.

A small local library for the prompts you use again and again. Add one, tag
it, find it, copy it to the clipboard. No account, no network, no API key.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence

DEFAULT_STORE = os.path.join(os.path.expanduser("~"), ".promptvault.json")


class UsageError(Exception):
    """A problem with the input, not a bug."""


# --------------------------------------------------------------------------
# Store
# --------------------------------------------------------------------------

def load(path: str) -> Dict:
    """Read the vault. A missing file is an empty vault."""
    if not os.path.exists(path):
        return {"version": 1, "prompts": []}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise UsageError("cannot read %s: %s" % (path, exc))
    if not isinstance(data, dict) or not isinstance(data.get("prompts"), list):
        raise UsageError("%s is not a prompt vault" % path)
    return data


def save(path: str, store: Dict) -> None:
    """Write the vault through a temp file, so a crash cannot truncate it."""
    folder = os.path.dirname(os.path.abspath(path))
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(store, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def clean_tags(raw: str) -> List[str]:
    tags: List[str] = []
    for part in re.split(r"[,\s]+", raw or ""):
        tag = part.strip().lower()
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def find(store: Dict, name: str) -> Optional[Dict]:
    for prompt in store["prompts"]:
        if prompt.get("name") == name:
            return prompt
    return None


def add(store: Dict, name: str, text: str, tags: Sequence[str],
        force: bool = False) -> Dict:
    """Add one prompt. Raise UsageError on a duplicate unless force is set."""
    name = (name or "").strip()
    if not name:
        raise UsageError("the prompt name is empty")
    if re.search(r"\s", name):
        raise UsageError("the prompt name must be one word, with no spaces")
    if not (text or "").strip():
        raise UsageError("the prompt text is empty")

    existing = find(store, name)
    if existing is not None:
        if not force:
            raise UsageError("a prompt named %s already exists (use --force to replace it)" % name)
        existing["text"] = text
        existing["tags"] = list(tags)
        existing["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return existing

    prompt = {
        "name": name,
        "text": text,
        "tags": list(tags),
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "used": 0,
    }
    store["prompts"].append(prompt)
    return prompt


def get(store: Dict, name: str) -> Dict:
    """Return one prompt and count the use."""
    prompt = find(store, name)
    if prompt is None:
        raise UsageError("no prompt named %s" % name)
    prompt["used"] = int(prompt.get("used", 0)) + 1
    return prompt


def remove(store: Dict, name: str) -> None:
    prompt = find(store, name)
    if prompt is None:
        raise UsageError("no prompt named %s" % name)
    store["prompts"].remove(prompt)


def search(store: Dict, query: str) -> List[Dict]:
    q = (query or "").lower()
    if not q:
        return list(store["prompts"])
    out = []
    for prompt in store["prompts"]:
        haystack = " ".join([
            str(prompt.get("name", "")),
            str(prompt.get("text", "")),
            " ".join(prompt.get("tags", [])),
        ]).lower()
        if q in haystack:
            out.append(prompt)
    return out


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def first_line(text: str, limit: int = 60) -> str:
    line = " ".join(str(text).split())
    if len(line) <= limit:
        return line
    return line[:limit].rsplit(" ", 1)[0] + "..."


def render_list(prompts: Sequence[Dict]) -> str:
    if not prompts:
        return "No prompts yet. Add one with: promptvault add NAME --text \"...\"\n"
    rows = []
    for prompt in prompts:
        rows.append((
            str(prompt.get("name", "")),
            ",".join(prompt.get("tags", [])),
            str(prompt.get("used", 0)),
            first_line(prompt.get("text", "")),
        ))
    name_w = max(len("NAME"), max(len(r[0]) for r in rows))
    tag_w = max(len("TAGS"), max(len(r[1]) for r in rows))
    used_w = max(len("USED"), max(len(r[2]) for r in rows))
    lines = ["%-*s  %-*s  %*s  %s" % (name_w, "NAME", tag_w, "TAGS", used_w, "USED", "FIRST LINE")]
    for name, tags, used, line in rows:
        lines.append("%-*s  %-*s  %*s  %s" % (name_w, name, tag_w, tags, used_w, used, line))
    return "\n".join(lines) + "\n"


def export_md(prompts: Sequence[Dict]) -> str:
    out = ["# Prompt vault", ""]
    for prompt in prompts:
        out.append("## %s" % prompt.get("name", ""))
        out.append("")
        tags = prompt.get("tags", [])
        if tags:
            out.append("Tags: %s" % ", ".join(tags))
            out.append("")
        out.append("Used: %s" % prompt.get("used", 0))
        out.append("")
        out.append("```text")
        out.append(str(prompt.get("text", "")).rstrip("\n"))
        out.append("```")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def copy_to_clipboard(text: str) -> bool:
    """Copy with pbcopy when it exists. Return True on success."""
    exe = shutil.which("pbcopy")
    if not exe:
        return False
    try:
        subprocess.run([exe], input=text.encode("utf-8"), check=True)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def dashboard(store_path: str) -> int:
    store = load(store_path)
    prompts = store["prompts"]
    print("PromptVault - %d prompt%s in %s"
          % (len(prompts), "" if len(prompts) == 1 else "s", store_path))
    print("")
    if prompts:
        top = sorted(prompts, key=lambda p: int(p.get("used", 0)), reverse=True)[:5]
        print("Most used:")
        for prompt in top:
            tags = ",".join(prompt.get("tags", []))
            print("  %3d  %-20s  %s" % (int(prompt.get("used", 0)),
                                        prompt.get("name", ""), tags))
        print("")
        print("Next: python3 promptvault.py get %s --copy" % top[0].get("name", ""))
    else:
        print("No prompts yet. Add the first one:")
        print("  python3 promptvault.py add code-review --tags code,git --text \"Review this diff\"")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="promptvault",
        description="Keep your prompts in one searchable place, and copy them fast.",
    )
    p.add_argument("--store", default=DEFAULT_STORE,
                   help="vault file (default: ~/.promptvault.json)")
    sub = p.add_subparsers(dest="command")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--store", default=argparse.SUPPRESS,
                        help="vault file (default: ~/.promptvault.json)")

    add_p = sub.add_parser("add", parents=[common], help="add a prompt")
    add_p.add_argument("name")
    add_p.add_argument("--tags", default="", help="comma-separated tags")
    add_p.add_argument("--text", help="the prompt text")
    add_p.add_argument("--file", help="read the prompt text from a file")
    add_p.add_argument("--force", action="store_true", help="replace an existing prompt")

    get_p = sub.add_parser("get", parents=[common], help="print one prompt")
    get_p.add_argument("name")
    get_p.add_argument("--copy", action="store_true", help="also copy it to the clipboard")

    list_p = sub.add_parser("list", parents=[common], help="list prompts")
    list_p.add_argument("--tag", help="only prompts with this tag")

    search_p = sub.add_parser("search", parents=[common], help="search name, text and tags")
    search_p.add_argument("query")

    rm_p = sub.add_parser("rm", parents=[common], help="remove a prompt")
    rm_p.add_argument("name")

    export_p = sub.add_parser("export", parents=[common], help="write a Markdown copy")
    export_p.add_argument("--md", default="prompts.md", help="output file (default: prompts.md)")
    return p


def _run(args: argparse.Namespace) -> int:
    if args.command is None:
        return dashboard(args.store)

    store = load(args.store)

    if args.command == "add":
        text = args.text
        if args.file:
            try:
                with open(args.file, "r", encoding="utf-8") as fh:
                    text = fh.read()
            except OSError as exc:
                raise UsageError("cannot read %s: %s" % (args.file, exc))
        if text is None:
            if sys.stdin.isatty():
                raise UsageError("give --text, --file, or pipe the text on stdin")
            text = sys.stdin.read()
        prompt = add(store, args.name, text, clean_tags(args.tags), force=args.force)
        save(args.store, store)
        print("saved %s (%d characters)" % (prompt["name"], len(prompt["text"])))
        return 0

    if args.command == "get":
        prompt = get(store, args.name)
        save(args.store, store)
        print(prompt["text"])
        if args.copy:
            if copy_to_clipboard(prompt["text"]):
                print("copied to the clipboard", file=sys.stderr)
            else:
                print("note: pbcopy not found, the text is above", file=sys.stderr)
        return 0

    if args.command == "list":
        prompts = store["prompts"]
        if args.tag:
            tag = args.tag.lower()
            prompts = [p for p in prompts if tag in p.get("tags", [])]
        sys.stdout.write(render_list(prompts))
        return 0

    if args.command == "search":
        sys.stdout.write(render_list(search(store, args.query)))
        return 0

    if args.command == "rm":
        remove(store, args.name)
        save(args.store, store)
        print("removed %s" % args.name)
        return 0

    if args.command == "export":
        with open(args.md, "w", encoding="utf-8") as fh:
            fh.write(export_md(store["prompts"]))
        print("wrote %s (%d prompts)" % (args.md, len(store["prompts"])))
        return 0

    raise UsageError("unknown command")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _run(args)
    except UsageError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
