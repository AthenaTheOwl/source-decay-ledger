"""Smoke tests for the CLI: validate, append, score, memo, dry-run."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "sources.yaml").write_text(
        """
- slug: alpha
  name: Alpha
  category: x
  fetch_kind: rss
  fetch_target: http://a
  added_on: 2026-01-01
  verdict: keep
""",
        encoding="utf-8",
    )
    return tmp_path


def _run(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    # Ensure the source tree is importable in tests
    repo_src = Path(__file__).parent.parent / "src"
    env["PYTHONPATH"] = str(repo_src) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "source_decay_ledger", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_cli_validate_passes(repo: Path) -> None:
    result = _run("validate", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "valid: 1 sources" in result.stdout


def test_cli_validate_fails_on_bad_registry(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "sources.yaml").write_text(
        "- slug: AAA\n  name: bad\n", encoding="utf-8"
    )
    result = _run("validate", cwd=tmp_path)
    assert result.returncode == 2


def test_cli_append_and_score_and_memo(repo: Path) -> None:
    # append a row
    res1 = _run(
        "append",
        "--week",
        "2026-W25",
        "--source",
        "alpha",
        "--evidence-url",
        "https://example.com/x",
        "--published-on",
        "2026-06-19",
        cwd=repo,
    )
    assert res1.returncode == 0, res1.stderr
    assert "appended 1 row" in res1.stdout
    # score
    res2 = _run("score", "--week", "2026-W25", cwd=repo)
    assert res2.returncode == 0, res2.stderr
    assert "scored 1 sources" in res2.stdout
    assert (repo / "data" / "scores" / "2026-W25.jsonl").exists()
    # memo
    res3 = _run("memo", "--week", "2026-W25", cwd=repo)
    assert res3.returncode == 0, res3.stderr
    memo_path = repo / "decisions" / "source-registry" / "2026-W25.md"
    assert memo_path.exists()
    assert "Source registry verdicts" in memo_path.read_text(encoding="utf-8")


def test_cli_memo_and_show_use_score_as_of_cutoff(repo: Path) -> None:
    # alpha (added 2026-01-01, no items) is 60 days old at the Monday cutoff:
    # PROBATION. Ageing it at the end of W10 (Sunday 2026-03-08, 66 days) or
    # against the current clock would give DROP.
    res = _run("score", "--week", "2026-W10", "--as-of", "2026-03-02T12:00:00Z", cwd=repo)
    assert res.returncode == 0, res.stderr
    res = _run("memo", "--week", "2026-W10", cwd=repo)
    assert res.returncode == 0, res.stderr
    memo_text = (repo / "decisions" / "source-registry" / "2026-W10.md").read_text(
        encoding="utf-8"
    )
    assert "- alpha (0 items in 90d, added 60d ago)" in memo_text
    res = _run("show", "--week", "2026-W10", cwd=repo)
    assert res.returncode == 0, res.stderr
    assert "verdicts: 0 keep, 1 probation, 0 drop" in res.stdout


def test_cli_show_ages_legacy_score_file_at_its_week_end(repo: Path) -> None:
    # A score file written before `as_of` existed: alpha (added 2026-01-01) is
    # 45 days old at the end of 2026-W07 (Sunday 2026-02-15), so PROBATION.
    # Ageing it against the current clock instead re-ages a frozen week to DROP.
    scores_dir = repo / "data" / "scores"
    scores_dir.mkdir(parents=True)
    (scores_dir / "2026-W07.jsonl").write_text(
        '{"source_slug":"alpha","count_90d":0,"count_30d":0,"last_seen_at":null}\n',
        encoding="utf-8",
    )
    res = _run("show", cwd=repo)
    assert res.returncode == 0, res.stderr
    assert "verdicts: 0 keep, 1 probation, 0 drop" in res.stdout


def test_cli_append_only_check_clean(repo: Path) -> None:
    _run(
        "append",
        "--week",
        "2026-W25",
        "--source",
        "alpha",
        "--evidence-url",
        "https://example.com/x",
        "--published-on",
        "2026-06-19",
        cwd=repo,
    )
    result = _run("append-only-check", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "verified 1 rows" in result.stdout


def test_cli_dry_run(repo: Path) -> None:
    result = _run("--week", "2026-W25", "--dry-run", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "valid: 1 sources" in result.stdout
    assert "would write data/scores/2026-W25.jsonl" in result.stdout


def test_cli_show_on_built_week(repo: Path) -> None:
    # build a week end-to-end, then `show` it with no week arg
    _run(
        "append",
        "--week",
        "2026-W25",
        "--source",
        "alpha",
        "--evidence-url",
        "https://example.com/x",
        "--published-on",
        "2026-06-19",
        cwd=repo,
    )
    _run("score", "--week", "2026-W25", cwd=repo)
    result = _run("show", cwd=repo)
    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert "weekly source verdicts, 2026-W25" in out
    assert "Alpha" in out  # source name, not slug
    assert "verdict" in out
    assert "top yield:" in out
    assert "kill list:" in out


def test_cli_show_no_data_exits_nonzero(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "sources.yaml").write_text(
        "- slug: alpha\n  name: Alpha\n  category: x\n  fetch_kind: rss\n"
        "  fetch_target: http://a\n  added_on: 2026-01-01\n  verdict: keep\n",
        encoding="utf-8",
    )
    result = _run("show", cwd=tmp_path)
    assert result.returncode == 1
    assert "no scored week" in result.stderr


def test_cli_memo_and_show_reject_week_off_the_iso_calendar(repo: Path) -> None:
    # 2027 has 52 ISO weeks: memo exits 2 with INVALID week, not a traceback.
    for cmd in ("memo", "show"):
        result = _run(cmd, "--week", "2027-W53", cwd=repo)
        assert result.returncode == 2, result.stderr
        assert "INVALID week" in result.stderr
        assert "Traceback" not in result.stderr


def test_cli_show_skips_stray_score_file(repo: Path) -> None:
    scores_dir = repo / "data" / "scores"
    scores_dir.mkdir(parents=True)
    row = '{"source_slug":"alpha","count_90d":0,"count_30d":0,"last_seen_at":null}\n'
    (scores_dir / "2026-W07.jsonl").write_text(row, encoding="utf-8")
    (scores_dir / "2026-W07-old.jsonl").write_text(row, encoding="utf-8")
    result = _run("show", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "weekly source verdicts, 2026-W07" in result.stdout


def test_cli_score_missing_registry_exits_two(tmp_path: Path) -> None:
    # score against a root with no data/sources.yaml must report a clean INVALID
    # registry line and exit 2, matching validate — not a raw traceback / exit 1.
    (tmp_path / "data").mkdir()
    result = _run("score", "--week", "2026-W25", cwd=tmp_path)
    assert result.returncode == 2, result.stderr
    assert "INVALID registry" in result.stderr


def test_cli_memo_missing_registry_exits_two(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    result = _run("memo", "--week", "2026-W25", cwd=tmp_path)
    assert result.returncode == 2, result.stderr
    assert "INVALID registry" in result.stderr


def test_cli_show_committed_artifact() -> None:
    # the real committed data ships a scored 2026-W25 week; `show` must read it
    repo_root = Path(__file__).resolve().parent.parent
    result = _run("show", "--week", "2026-W25", cwd=repo_root)
    assert result.returncode == 0, result.stderr
    assert "weekly source verdicts" in result.stdout
    assert "verdicts:" in result.stdout


def test_latest_publication_opens_citation_review() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    result = _run("show", "--week", "2026-W50", cwd=repo_root)
    assert result.returncode == 0, result.stderr
    assert "15 Top Signals" in result.stdout
    assert result.stdout.count("| [W") == 15
    assert "unsubscribe decisions need separate attribution" in result.stdout

def test_same_week_readers_can_open_both_editions(repo: Path) -> None:
    folder = repo / "decisions" / "citation-review"
    folder.mkdir(parents=True)
    (folder / "2026-W07.md").write_text("A public citation review", encoding="utf-8")
    assert _run("score", "--week", "2026-W07", cwd=repo).returncode == 0
    assert _run("show", cwd=repo).stdout.strip() == "A public citation review"
    assert "weekly source verdicts, 2026-W07" in _run("show", "--edition", "scores", cwd=repo).stdout
    assert _run("score", "--week", "2026-W08", cwd=repo).returncode == 0
    assert "2026-W08" in _run("show", cwd=repo).stdout
    assert _run("show", "--edition", "citations", cwd=repo).stdout.strip() == "A public citation review"
