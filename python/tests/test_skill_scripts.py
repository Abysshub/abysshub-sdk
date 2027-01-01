"""The abyss-widget skill's scripts, run as an agent runs them, on folders built here."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "abyss-widget" / "scripts"


def contents(root: Path, leave_out: Path | None = None) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file() and leave_out not in p.parents}


def test_record_original_records_a_run_in_a_scratch_copy_and_never_overwrites(tmp_path: Path) -> None:
    original = tmp_path / "tool"
    original.mkdir()
    (original / "tool.py").write_text(
        "import sys\n"
        "rows = open(sys.argv[1]).read().splitlines()\n"
        "print('read', len(rows), 'rows')\n"
        "open('total.txt', 'w').write(str(len(rows)))\n"
    )
    cases = tmp_path / "port" / "cases"
    case = cases / "ordinary"
    (case / "files").mkdir(parents=True)
    (case / "files" / "in.csv").write_text("a\nb\nc\n")
    (case / "case.json").write_text(json.dumps({"input": {"table": {"file": "files/in.csv"}}}))
    (cases / "other").mkdir()
    (cases / "other" / "case.json").write_text("{}")
    (tmp_path / "port" / "original-run" / ".venv" / "bin").mkdir(parents=True)
    before = (contents(original), contents(cases, case / "original"))

    def record() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "record_original.py"), str(case), "--original", str(original),
             "--", sys.executable, "tool.py", "files/in.csv"],
            capture_output=True, text=True,
        )

    first = record()
    assert first.returncode == 0, first.stdout + first.stderr
    assert "read 3 rows" in (case / "original" / "log.txt").read_text()
    assert (case / "original" / "total.txt").read_text() == "3"
    assert sorted(p.name for p in (case / "original").iterdir()) == ["log.txt", "total.txt"]
    assert (contents(original), contents(cases, case / "original")) == before

    (case / "original" / "log.txt").unlink()
    second = record()
    assert second.returncode == 1
    assert not (case / "original" / "log.txt").exists()
    assert contents(case / "original") == {"total.txt": b"3"}


def test_run_local_gives_the_text_a_widget_passes_to_sys_exit_as_the_failed_runs_message(tmp_path: Path) -> None:
    widget = tmp_path / "widget"
    widget.mkdir()
    (widget / "requirements.txt").write_text("")
    (widget / "interface.json").write_text(json.dumps([{"type": "text-field", "name": "how", "label": "How"}]))
    (widget / ".env").write_text("LONG_KEY=sk-abcdefgh\nSHORT_KEY=abc1234\n")
    (widget / "run.py").write_text(
        "import os, sys\n"
        "how = os.environ['how']\n"
        "if how == 'stated':\n"
        "    sys.exit('  The CSV has no total_amount column; key sk-abcdefgh, pin abc1234.\\n')\n"
        "if how == 'long':\n"
        "    raise SystemExit('x' * 1200)\n"
        "if how == 'plain':\n"
        "    print('The CSV has no total_amount column.', file=sys.stderr)\n"
        "    sys.exit(1)\n"
        "raise ValueError('no total_amount')\n"
    )
    cases = tmp_path / "port" / "cases"
    for how in ("stated", "long", "plain", "crash"):
        (cases / how).mkdir(parents=True)
        (cases / how / "case.json").write_text(json.dumps({"input": {"how": how}}))

    done = subprocess.run(
        [sys.executable, str(SCRIPTS / "run_local.py"), str(widget), *(str(c) for c in sorted(cases.iterdir())),
         "--python", sys.executable],
        capture_output=True, text=True,
    )
    assert done.returncode == 1, done.stdout + done.stderr
    runs = tmp_path / "port" / "runs" / "local"
    errors = {run.name: json.loads((run / "run.json").read_text())["error"] for run in runs.iterdir()}
    assert errors["stated"] == {
        "code": "widget_fault", "message": "The CSV has no total_amount column; key [hidden], pin abc1234.",
    }
    assert errors["long"] == {"code": "widget_fault", "message": "x" * 1000}
    assert errors["plain"] == errors["crash"] == {"code": "widget_fault", "message": "run.py exited with 1; see log.txt"}
    crash_log = (runs / "crash" / "log.txt").read_text()
    assert "ValueError: no total_amount" in crash_log and "runpy" not in crash_log


def run_with_uploads(tmp_path: Path, bundled: dict[str, str], fields: list[dict], uploads: dict[str, list[str]]) -> dict:
    """Run a Widget that reports each file Field's variable and every file in its folder, and return its Result.

    uploads maps a Field's name to its files' names; each file holds "<Field> <its place in the list>".
    """
    widget = tmp_path / "widget"
    for name, text in {
        **bundled,
        "requirements.txt": "",
        "interface.json": json.dumps([{"type": "file", "label": field["name"], **field} for field in fields]),
        "run.py": (
            "import json, os, pathlib\n"
            "fields = [f['name'] for f in json.load(open('interface.json'))]\n"
            "files = {p.as_posix(): p.read_text() for p in pathlib.Path('.').rglob('*') if p.is_file()}\n"
            "result = {'variables': {f: os.environ[f] for f in fields}, 'files': files}\n"
            "json.dump(result, open('output/output.json', 'w'))\n"
        ),
    }.items():
        (widget / name).parent.mkdir(parents=True, exist_ok=True)
        (widget / name).write_text(text)
    case = tmp_path / "port" / "cases" / "case"
    given = {}
    for field in fields:
        given[field["name"]] = []
        for i, name in enumerate(uploads[field["name"]]):
            src = case / "files" / field["name"] / str(i) / name
            src.parent.mkdir(parents=True)
            src.write_text(f"{field['name']} {i}")
            given[field["name"]].append({"file": src.relative_to(case).as_posix()})
    # Sent in the opposite order of interface.json, which alone decides who keeps a name.
    (case / "case.json").write_text(json.dumps({"input": dict(reversed(list(given.items())))}))

    done = subprocess.run(
        [sys.executable, str(SCRIPTS / "run_local.py"), str(widget), str(case), "--python", sys.executable],
        capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    return json.loads((tmp_path / "port" / "runs" / "local" / "case" / "run.json").read_text())["result"]


@pytest.mark.parametrize(
    ("bundled", "upload", "lands"),
    [
        ({"report.csv": "bundled"}, "report.csv", "1-report.csv"),
        ({"report.csv": "bundled", "1-report.csv": "bundled too"}, "report.csv", "2-report.csv"),
        ({"report/notes.txt": "bundled"}, "report", "1-report"),
        ({}, ".report.csv", "1-.report.csv"),
        ({"other.csv": "bundled"}, "report.csv", "report.csv"),
    ],
    ids=["bundled file", "bundled number", "bundled folder", "leading dot", "free"],
)
def test_run_local_puts_a_number_in_front_of_an_upload_whose_name_is_taken(
    tmp_path: Path, bundled: dict[str, str], upload: str, lands: str
) -> None:
    result = run_with_uploads(tmp_path, bundled, [{"name": "table"}], {"table": [upload]})
    assert result["variables"] == {"table": lands}
    assert result["files"][lands] == "table 0"
    assert {name: result["files"][name] for name in bundled} == bundled


def test_run_local_gives_two_fields_uploads_of_one_name_a_file_each(tmp_path: Path) -> None:
    result = run_with_uploads(tmp_path, {}, [{"name": "old"}, {"name": "new"}],
                              {"old": ["report.csv"], "new": ["report.csv"]})
    assert result["variables"] == {"old": "report.csv", "new": "1-report.csv"}
    assert (result["files"]["report.csv"], result["files"]["1-report.csv"]) == ("old 0", "new 0")


def test_run_local_numbers_repeated_and_taken_names_in_a_multi_file_fields_folder(tmp_path: Path) -> None:
    result = run_with_uploads(
        tmp_path, {"photos/logo.png": "bundled"}, [{"name": "photos", "multiple": True}],
        {"photos": ["a.png", "a.png", "b.png", "logo.png", ".c.png"]},
    )
    paths = json.loads(result["variables"]["photos"])
    assert paths == ["photos/1-a.png", "photos/2-a.png", "photos/b.png", "photos/1-logo.png", "photos/1-.c.png"]
    assert [result["files"][path] for path in paths] == [f"photos {i}" for i in range(5)]
    assert result["files"]["photos/logo.png"] == "bundled"
