# What a Widget is

The facts a Widget must satisfy, as Abyss runs it. Consult this while you write `interface.json` and `run.py`, and again whenever a run behaves differently on Abyss than on the Creator's machine.

- [The project](#the-project)
- [The Fields: `interface.json`](#the-fields-interfacejson)
- [How inputs reach `run.py`](#how-inputs-reach-runpy)
- [Outputs and the Result](#outputs-and-the-result)
- [Secrets: Creator Environment](#secrets-creator-environment)
- [Limits](#limits)
- [How a run ends](#how-a-run-ends)
- [A complete `run.py`](#a-complete-runpy)

## The project

A Widget is a folder of Python, uploaded as it is:

- **`run.py`** at the root. Abyss runs `python3 run.py` from the folder's root.
- **`requirements.txt`** at the root, even when it is empty. It is installed once with `pip install -r requirements.txt` when the Widget is built, never during a run (see [Dependencies](#dependencies)).
- **`requirements.system`**, optional: apt package names, separated by spaces or newlines, installed with `apt-get install` at build time. Write only names in it; a comment breaks the build.
- **`interface.json`**, optional but always worth writing: the Fields, imported by the create wizard (see below).
- **`abyss.json`** and **`test_inputs.json`**, for the `abysshub publish` command (ABYSS.md, step 3): the **Publish File** holds the listing and the thumbnail's path, and is never uploaded; the **Test Inputs** hold the Test Run's input, one value per Field, and are uploaded with the folder, as `interface.json` is.
- **Any other files** the code needs: templates, models, fonts, small data. The whole folder may be up to 512 MiB.

The runtime is **Ubuntu 24.04 with Python 3.12**, in a virtualenv. Python is the only runtime: a tool written in another language ports by rewriting its logic in Python, or by calling a binary that apt installs.

### Dependencies

- **Pin everything the Widget's virtualenv holds**, not just what `run.py` imports: `pip freeze > requirements.txt` from the virtualenv the local runs used. The build installs whatever is newest for anything left unpinned.
- **Every pinned version must have no known critical vulnerability.** The build scans the image and refuses one with a fixable CRITICAL CVE. The Creator's Test Run then fails with *"This Widget's build was refused: …"*, which names each package, its installed version, its CVE ids and the version that fixes it. Check the pins before the upload, from any Python 3.9+, in a virtualenv of its own, `port/.venv-audit` (`work/.venv-audit` for a built Widget):

  ```bash
  python3 -m venv port/.venv-audit && port/.venv-audit/bin/pip install -q --upgrade pip pip-audit
  port/.venv-audit/bin/pip-audit -r <widget>/requirements.txt
  ```

  `pip-audit` lists every known advisory, of any severity, while the build refuses only a fixable critical one. Move each flagged pin to a version `pip-audit` passes, and run the Cases again. Keep a flagged version only when the Widget needs that exact one (a pickled model saved with it) and none of its advisories is critical (look each id up), and say so in the hand-over.
- **Each version must install on Python 3.12 for x86_64 Linux**, the architecture Abyss builds and runs every Widget on: pure Python, or with a `cp312` `manylinux` x86_64 wheel on PyPI. A wheel built only for arm64 (aarch64) does not install there. Ubuntu 24.04 takes `manylinux` wheels up to `manylinux_2_39`. Check every pin from any machine, without installing anything, with the audit virtualenv's pip (its `--platform` takes one exact tag, hence one per glibc version):

  ```bash
  port/.venv-audit/bin/pip install --dry-run --ignore-installed --only-binary=:all: \
    --python-version 3.12 --implementation cp --platform manylinux2014_x86_64 \
    $(printf -- '--platform manylinux_2_%s_x86_64 ' $(seq 5 39)) \
    -r <widget>/requirements.txt
  ```

  It ends with `Would install …` when every pin installs, and stops at the first pin it refuses (*No matching distribution*). That pin has no wheel for Abyss: the build compiles it from source, and it may need apt packages in `requirements.system`. Move it to a version that has a `cp312` `manylinux` x86_64 wheel, and run the Cases again. Or keep it, when it is pure Python shipped only as source and it built into the local runs' virtualenv, `port/.venv`; then check the other pins by running the command again on a copy of `requirements.txt` in `port/` without that line.
- **No pin may be yanked.** A version PyPI marks as yanked still installs when pinned exactly, but its maker withdrew it; the command above prints *The candidate selected … is a yanked version* for one. Move it to the nearest version that is not yanked, and run the Cases again. Keep it only for the reason a flagged pin is kept (the Widget needs that exact version), and say so in the hand-over.

### What the uploader leaves out

The uploader, on the website as in `abysshub publish`, leaves out what no Widget can depend on: `.git`, `.venv`, `venv`, `node_modules`, `__pycache__`, `.ipynb_checkpoints`, `.DS_Store`, `*.egg-info` and similar caches anywhere in the tree, any folder holding a virtualenv, and an `output/` folder. A `.env` **at the root** is left out too, and its variables are copied into Creator Environment (see [Secrets](#secrets-creator-environment)); `abysshub publish` leaves out its `.env.*` variants as well, and the Publish File with its thumbnail, and prints a `Left out …` line for each. A root `Dockerfile` or `.dockerignore` uploads but isn't used, and the line under the tree says so: Abyss builds from `requirements.txt` and `requirements.system`, so whatever the Dockerfile installs belongs in those two files. A project may not contain `.docx`, `.pptx`, `.xlsx`, `.xls`, `.zip`, `.rar` or `.tar.gz` files: convert a bundled spreadsheet to CSV, and a document template to HTML or Markdown.

## The Fields: `interface.json`

The Widget Interface is an ordered list of Fields: the form a person fills on the Widget's page, and the `input` a caller sends through the API. Declare it in `interface.json` at the root, a JSON **array** of Field objects. The create wizard imports it on upload; one bad entry rejects the whole file, so keep it exact.

Every Field has:

| Key | Meaning |
|---|---|
| `type` | one of the eight below |
| `name` | the environment variable the run receives: a letter, then letters, digits or `_` (`^[a-zA-Z][a-zA-Z0-9_]*$`), unique in the list |
| `label` | what the form shows above the Field |
| `placeholder` | optional hint inside an empty Field |
| `default` | optional starting value |
| `isRequired` | `true` or `false`; write it on every Field, since a missing one counts as `true` |

The eight types and their own keys:

| `type` | For | Own keys |
|---|---|---|
| `text-field` | one line of text | `minLength`, `maxLength`, `pattern` (a regex) |
| `text-area` | several lines of text, or small JSON | `minLength`, `maxLength`, `pattern` |
| `number-field` | a number | `min`, `max`, `step` |
| `select` | one choice from a dropdown | `options`: a non-empty array of strings |
| `radio-group` | one choice, all shown | `options`: a non-empty array of strings |
| `checkbox-group` | several choices | `options`: a non-empty array of strings, `minItems`, `maxItems` |
| `date-field` | a calendar date | `fromYear`, `toYear` |
| `file` | one or more uploaded files | `mimes`, `multiple`, `maxFiles`, `maxFileSizeMB` |

- `options` are plain strings, never `{label, value}` objects: the string is both what the form shows and what the run receives.
- `mimes` is a list of **file extensions** without the dot: `["pdf"]`, `["csv", "txt"]`, `["png", "jpg"]` (`jpg` and `jpeg` are the same). A file whose extension is not listed is refused, and MIME types such as `image/png` match nothing. An empty list `[]` takes any file. Write `mimes` on every file Field.
- `maxFileSizeMB` caps one file below the platform's 512 MiB.
- `default` is the form's starting value only. A program calling through the API that leaves a Field out sends nothing for it, so `run.py` supplies its own default as well.
- `step` sets the form's increments only. Abyss refuses a number outside `min` and `max`, never one between steps, so `run.py` checks a whole number itself when that matters.
- A Field has no description or help text: put the hint in `label` and `placeholder`.
- Avoid the names `version` and `creator_ref`, which never reach the run, and `BUCKET_NAME`, `WIDGET_NAME`, `BASE_URL` and `INTERFACE_JSON`, which the platform overwrites.

**A Widget that takes either a few values or a file of them** (one customer's numbers, or a CSV of customers) marks every one of those Fields `"isRequired": false`. Its `run.py` fails with one sentence when the run has neither, only some, or both, and the file Field's `label` says it replaces the others.

```json
[
  {"type": "file", "name": "invoice", "label": "Invoice PDF", "isRequired": true, "mimes": ["pdf"], "multiple": false, "maxFileSizeMB": 20},
  {"type": "select", "name": "currency", "label": "Currency", "isRequired": true, "options": ["EUR", "USD", "GBP"], "default": "EUR"},
  {"type": "number-field", "name": "vat_rate", "label": "VAT rate (%)", "isRequired": false, "min": 0, "max": 50, "step": 0.5, "default": 20},
  {"type": "checkbox-group", "name": "sections", "label": "Sections to include", "isRequired": false, "options": ["summary", "lines", "totals"]},
  {"type": "date-field", "name": "due", "label": "Due date", "isRequired": false},
  {"type": "text-area", "name": "notes", "label": "Notes for the report", "isRequired": false, "maxLength": 2000}
]
```

## How inputs reach `run.py`

Each Field arrives as an environment variable named exactly like the Field, and its value is **always a string**:

| `type` | The variable holds |
|---|---|
| `text-field`, `text-area` | the text, trimmed at both ends |
| `number-field` | the number as text: `"3"`, `"2.5"` |
| `select`, `radio-group` | the chosen option |
| `checkbox-group` | a JSON array of the chosen options, each as it was sent: `["a/b","é"]` |
| `date-field` | `MM/DD/YYYY`: `"03/15/2026"` |
| `file` | the file's path, relative to the folder's root: `"invoice.pdf"`. With `multiple: true`, a JSON array of paths in a folder named for the Field: `["photos/a.png","photos/b.png"]`, with a number in front of a repeated name (`photos/1-a.png`, `photos/2-a.png`) |

- **An optional Field left empty is absent or empty.** Read it with a default: `read("notes") or ""`.
- **Read the file at the path the variable names.** A single file lands at the folder's root under its uploaded name, stripped to letters, digits, `.`, `_`, ` ` and `-`. When that name is taken, the lowest free number goes in front of it: `report.csv` lands as `1-report.csv`. A name is taken when the Widget's folder has a file or a folder at that path, when another Field's upload already has it, or when it starts with a dot; the same holds inside a multi-file Field's folder. The variable always holds the name the file really has. So never assume a fixed input file name: code that opens a bundled file's name reads the bundled file, never the upload. And still give no file you bundle at the root an extension that a file Field's `mimes` accepts: code that searches the folder for the upload finds both files.
- **A value is the string as it was sent.** Abyss hands every value over, Fields and secrets alike, unchanged: a text area keeps its newlines, and a secret (a PEM key, a service account's JSON) keeps its own. Read every value through one helper that supplies the default for an absent or empty one:

```python
import json
import os


def read(name, default=None):
    """A Field's or a secret's value, or default when it is absent or empty."""
    value = os.environ.get(name, "")
    return default if value == "" else value


def read_list(name):
    """A checkbox-group's options, or a multi-file Field's paths."""
    value = read(name)
    return json.loads(value) if value else []
```

`scripts/run_local.py` hands values over the same way, so a local run sees what a run on Abyss sees.

## Outputs and the Result

- **Write every output file under `output/`**, relative to the folder's root (`os.makedirs("output", exist_ok=True)`). Subfolders are kept. Each file reaches the run's page, and the caller's `output_files`, under its path inside `output/`.
- **The Result** is `output/output.json`: valid JSON of at most 256 KB. It is what the caller reads as `run.result`, so put the answer there, in the shape a program would want: numbers as numbers, one key per fact. A Result that is missing, too big or not JSON is dropped (the run still succeeds), so write it last, after the files.
- **A run that writes nothing in `output/` fails**, even when `run.py` exits cleanly. Write at least the Result.
- Logs are what `run.py` prints, stdout and stderr together; the last 1000 lines are kept. Print progress and the reason for a failure there, never a secret.

## Secrets: Creator Environment

A key, a password or a token lives in **Creator Environment**, the Widget's encrypted variables, set by the Creator on the website and given to each run at its start as ordinary environment variables. Code reads them like any other variable (`read("OPENAI_API_KEY")`) and never contains one.

- A name is a letter or `_`, then letters, digits or `_`, at most 128 characters; a value is at most 8192 characters.
- A Field and a secret never share a name: when they do, the Field wins and the secret is dropped.
- Locally, the secrets live in a `.env` at the Widget folder's root (`NAME=value` lines). It reaches a run as environment, never as a file: the website's uploader and `abysshub publish` alike keep it out of the upload and copy its variables into Creator Environment, the command before its Test Run, naming each one and never its value. A value that is an Abyss API key is never sent. Keep that file out of version control. A Widget without secrets has no `.env`.
- **`load_dotenv()` works as it is.** On Abyss the values are already in the environment, so the code reads them as it did locally. Code that opens the `.env` file itself (`open(".env")`, `dotenv_values()`) gets nothing on Abyss: read the environment instead.
- **A re-picked `.env` keeps the website's values.** When the Creator uploads the folder again and its `.env` gives a different value for a name the Widget already has (a changed key, usually), the Widget keeps the website's value. The notice lists those names, never their values, and pressing **Use the file's values** saves the file's values for exactly those names. The press is offered only right after the pick. `abysshub publish` keeps the Widget's values the same way, and `--use-env-file` is its **Use the file's values**.
- **A name the Creator's account also sets.** When the `.env` gives it a different value, the file's value is saved on the Widget, so the Widget's own value wins, as it did locally. With the same value it is skipped, and the Widget uses the account's.

## Limits

| Limit | Value |
|---|---|
| One run | 30 minutes, then it is stopped |
| Machine | 2 shared CPUs, 4 GB of memory |
| One input file | 512 MiB, or the Field's `maxFileSizeMB` |
| One output file | 512 MiB |
| All of a run's outputs | 2 GiB |
| The project | 512 MiB |

A run may call the internet, such as a hosted model's API.

## How a run ends

| `run.py` | The run |
|---|---|
| exits 0 and wrote into `output/` | **succeeded** |
| ends by `sys.exit("…")` with text | **failed** with `widget_fault`, and the text is the run's message |
| exits non-zero any other way (an uncaught exception, `sys.exit(1)`) | **failed** with `widget_fault` |
| exits 0 but `output/` is empty, or an output is over a limit | **failed** with `widget_fault` |
| is still running at 30 minutes | **failed** with `budget_exceeded` |

When the input is wrong (a PDF that is not an invoice, a CSV missing a column), end with `sys.exit("one plain sentence")` saying what is wrong (`raise SystemExit("…")` is the same). That sentence is the run's reason, and who reads what differs:

- **The reason** reaches everyone who ran the Widget: a person on the website's run page, and a program through the API as the failed run's `error.message`, with `error.code` still `widget_fault`. Abyss trims it and keeps at most 1,000 characters, and each of the Widget's Creator Environment values of 8 characters or more found in it reads `[hidden]`. Still, never put a secret in it.
- **The log** is read only by the Widget's Creator, on the website. Through the API, only a Test Run carries logs.
- **The generic words** (*"Error encountered while executing run.py"*) stay for every other ending: an uncaught exception, `sys.exit(1)`, `sys.exit("")`, a run stopped at 30 minutes or killed. A sentence printed before `sys.exit(1)` goes only to the log.
- **The listing:** after three failed runs in a row, a public Widget is not listed until its Creator's next succeeded run. A run that ends by `sys.exit` with text neither counts toward those three nor breaks them; a crash counts. So a bad input fails with its sentence, and a good input never fails.

## A complete `run.py`

```python
"""Counts the words in a text file and writes a summary."""
import json
import os
import re
import sys


def read(name, default=None):
    value = os.environ.get(name, "")
    return default if value == "" else value


def main():
    path = read("document")
    if not path or not os.path.isfile(path):
        sys.exit("No document arrived.")
    top = int(read("top", "10"))

    with open(path, encoding="utf-8", errors="replace") as f:
        words = re.findall(r"[\w']+", f.read().lower())
    counts = {}
    for word in words:
        counts[word] = counts.get(word, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top]

    os.makedirs("output", exist_ok=True)
    with open("output/top-words.csv", "w", encoding="utf-8") as f:
        f.write("word,count\n")
        f.writelines(f"{word},{n}\n" for word, n in ranked)
    with open("output/output.json", "w", encoding="utf-8") as f:
        json.dump({"words": len(words), "distinct": len(counts), "top": dict(ranked)}, f)


if __name__ == "__main__":
    main()
```

with this `interface.json`:

```json
[
  {"type": "file", "name": "document", "label": "A text file", "isRequired": true, "mimes": ["txt", "md"], "multiple": false},
  {"type": "number-field", "name": "top", "label": "How many words to list", "isRequired": false, "min": 1, "max": 100, "step": 1, "default": 10}
]
```
