"""The abyss-widget skill's scripts, run as an agent runs them, on folders built here."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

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
        [sys.executable, str(SCRIPTS / "run_local.py"), str(widget), *(str(cases / c) for c in sorted(os.listdir(cases))),
         "--python", sys.executable],
        capture_output=True, text=True,
    )
    assert done.returncode == 1, done.stdout + done.stderr
    runs = tmp_path / "port" / "runs" / "local"
    errors = {case: json.loads((runs / case / "run.json").read_text())["error"] for case in os.listdir(cases)}
    assert errors["stated"] == {
        "code": "widget_fault", "message": "The CSV has no total_amount column; key [hidden], pin abc1234.",
    }
    assert errors["long"] == {"code": "widget_fault", "message": "x" * 1000}
    assert errors["plain"] == errors["crash"] == {"code": "widget_fault", "message": "run.py exited with 1; see log.txt"}
    crash_log = (runs / "crash" / "log.txt").read_text()
    assert "ValueError: no total_amount" in crash_log and "runpy" not in crash_log
