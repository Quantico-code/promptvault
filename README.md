# promptvault

Keep your prompts in one searchable place, and copy them fast. One file, no
account, no API key.

Good prompts are written once and then lost. They end up in a note, a chat
history, and a file called `prompts2-final.txt`. The next week you write the
same instructions again, with small differences you cannot remember.

This tool is a small local library for those prompts. Add one, tag it, find
it, and copy it to the clipboard in one command. The store is a JSON file you
can read and back up.

## Contents

- [The problem](#the-problem)
- [Requirements](#requirements)
- [Install](#install)
- [The macOS app](#the-macos-app)
- [Quick start](#quick-start)
- [Examples](#examples)
- [Options](#options)
- [How it works](#how-it-works)
- [Limits](#limits)
- [Troubleshooting](#troubleshooting)
- [Tests](#tests)
- [Project layout](#project-layout)
- [Licence](#licence)
- [Credits](#credits)

## The problem

A prompt is a small program written in English. Like a program, it is worth
keeping, naming and reusing. Unlike a program, it has no editor, no version
control and no search. It lives in whatever window you typed it in.

A cloud prompt library fixes the search and adds an account, a sync and a
terms page. For a handful of prompts, that is too much. This tool keeps them
in one file and gives you six commands: add, get, list, search, rm, export.

## Requirements

- Python 3.9 or newer. No packages to install.
- macOS for the `.app` bundle and for `pbcopy`. The tool itself runs on Linux
  and Windows; `--copy` says so when `pbcopy` is missing.

## Install

**1. Clone and run:**

```bash
git clone https://github.com/Quantico-code/promptvault
cd promptvault
python3 promptvault.py --store demo.json add code-review --tags code,git --file examples/code-review.txt
```

**2. One file, no install:**

```bash
curl -fsSL https://raw.githubusercontent.com/Quantico-code/promptvault/main/promptvault.py -o promptvault.py
python3 promptvault.py list
```

**3. Install as a command:**

```bash
pipx install git+https://github.com/Quantico-code/promptvault
promptvault list
```

## The macOS app

```bash
./make-app.sh
open PromptVault.app
```

`make-app.sh` builds `PromptVault.app` in this folder. It uses
`assets/icon.png` for the icon and writes a small `run.command` that runs the
tool here. Double-click the app and Terminal opens with the dashboard. Drag
the app to `/Applications` to keep it. If you move the folder, run
`./make-app.sh` again.

The app runs `promptvault` with no arguments. With no arguments the tool shows
the number of prompts, the five most used, and the next command to try.

## Quick start

```bash
python3 promptvault.py add code-review --tags code,git --file examples/code-review.txt
python3 promptvault.py list
python3 promptvault.py get code-review --copy
```

The first command saves the sample prompt. The last one prints it and puts it
on the clipboard.

## Examples

**Add a prompt from a file:**

```
$ python3 promptvault.py --store demo.json add code-review --tags code,git --file examples/code-review.txt
saved code-review (170 characters)
```

**Add one inline:**

```bash
python3 promptvault.py add explain-error --tags code,teach --text "Explain this error in one paragraph. Name the cause, then the fix."
```

**List them:**

```
$ python3 promptvault.py --store demo.json list
NAME           TAGS        USED  FIRST LINE
code-review    code,git       0  Review this diff for bugs. List each problem on one line,...
explain-error  code,teach     0  Explain this error in one paragraph. Name the cause, then...
```

**Get one, and copy it:**

```
$ python3 promptvault.py --store demo.json get code-review
Review this diff for bugs. List each problem on one line, with the file and
line number. Do not suggest style changes. If you find no bugs, say "no bugs
found" and stop.
```

With `--copy` the same text goes to the clipboard, and the tool says so on
stderr. The `USED` count goes up by one.

**Search name, text and tags:**

```bash
python3 promptvault.py search git
```

**Write a Markdown copy:**

```bash
python3 promptvault.py export --md prompts.md
```

**Remove one:**

```bash
python3 promptvault.py rm explain-error
```

**The dashboard, with no arguments:**

```
$ python3 promptvault.py --store demo.json
PromptVault - 2 prompts in demo.json

Most used:
    1  code-review           code,git
    0  explain-error         code,teach

Next: python3 promptvault.py get code-review --copy
```

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--store PATH` | `~/.promptvault.json` | the vault file |
| `add NAME` | required | add a prompt; the name is one word |
| `--tags a,b` | empty | tags, comma or space separated |
| `--text TEXT` | none | the prompt text |
| `--file PATH` | none | read the text from a file |
| `--force` | off | replace a prompt with the same name |
| `get NAME` | required | print one prompt and count the use |
| `--copy` | off | also send it to `pbcopy` |
| `list` | all | list prompts |
| `--tag T` | none | only prompts with this tag |
| `search QUERY` | required | substring match on name, text and tags |
| `rm NAME` | required | remove one prompt |
| `export` | all | write a Markdown copy |
| `--md PATH` | `prompts.md` | where `export` writes |

## How it works

1. The store is one JSON object with a `prompts` list. A missing file is an
   empty vault, not an error.
2. `add` checks the name and the text, then appends a record with `name`,
   `text`, `tags`, `created` and `used`. A duplicate name is refused unless
   `--force` is set.
3. `get` finds the prompt, adds one to `used`, and prints the text. With
   `--copy` it also pipes the text to `pbcopy` when that command exists.
4. `search` lowercases the name, text and tags and looks for the query as a
   substring. `list --tag` compares whole tags.
5. Every write goes to a temp file first, then replaces the store. A crash
   cannot leave a half-written vault.
6. `export` writes the prompts as Markdown, one section each, with the text in
   a fenced block.

## Limits

- The store is plain text. It is not encrypted. Do not keep secrets in it.
- There is no sync and no server. Copy the JSON file to move the vault.
- A prompt is plain text. There are no variables, no templates and no
  per-model settings.
- Names are one word, so they are easy to type. Use dashes for two words.
- There is no version history. `--force` replaces the old text.
- `--copy` needs `pbcopy`. On Linux, read the printed text instead.

## Troubleshooting

**`a prompt named x already exists`** Use another name, or `--force` to
replace the text and tags. The `used` count is kept.

**`pbcopy not found`** The text is printed above the note, so nothing is lost.
On Linux, pipe the output: `promptvault get x | xclip -selection clipboard`.

**`cannot read ...`** The store file is not valid JSON. Open it in an editor
and fix the syntax, or move it aside to start a new vault. The tool will not
overwrite a file it cannot read.

**`the prompt name must be one word`** Replace the space with a dash:
`code review` becomes `code-review`.

**The dashboard shows a prompt I removed.** Check `--store`. The default is
`~/.promptvault.json`; a test or a demo may have used another file.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

31 tests. No network needed. The clipboard is stubbed in the tests, so nothing
is copied.

## Project layout

```
promptvault/
  promptvault.py              the whole tool
  examples/code-review.txt    a sample prompt
  tests/test_promptvault.py   31 tests
  assets/icon.png             app icon
  make-app.sh                 builds PromptVault.app
  README.md
  LICENSE
  pyproject.toml
```

## Licence

The No-Selling Licence v1.0. Copyright (c) 2026 Quanti. Founded by Lucas Owen.
Free to use, not free to sell. See `LICENSE`.
Commercial use needs a written licence and the credit terms in section 4.

## Credits

- Python standard library only. No runtime dependencies.
- `pbcopy` is part of macOS. This tool is not affiliated with Apple.
