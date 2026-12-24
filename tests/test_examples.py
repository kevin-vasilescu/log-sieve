from pathlib import Path

import pytest

from log_sieve.cli import main
from log_sieve.diff import diff_results
from log_sieve.mask import mask_token
from log_sieve.mine import mine_files

FX = Path(__file__).parent / "fixtures" / "small"
A, B = FX / "a.log", FX / "b.log"


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("550e8400-e29b-41d4-a716-446655440000", "<UUID>"), ("10.0.0.1", "<IP>"), ("999.1.1.1", "999.1.1.1"),
        ("0x1F", "<HEX>"), ("42", "<NUM>"), ("-3.5", "<NUM>"), ("3.5.1", "3.5.1"), ("v2", "v2"),
        ("id=42", "id=<NUM>"), ("id=abc", "id=abc"), ("a=b=5", "a=b=5"), ("=5", "=5"),
        ("(42),", "(<NUM>),"), ("[10.0.0.1]", "[<IP>]"), ("ip=10.0.0.1", "ip=<IP>"),
        ("bob@example.com", "<EMAIL>"), ("/dev/sda1", "/dev/sda1"), ("key=abc123", "key=abc123"),
    ],
)
def test_masking(token: str, expected: str) -> None:
    assert mask_token(token) == expected


def test_keep_emails() -> None:
    assert mask_token("bob@example.com", keep_emails=True) == "bob@example.com"


def test_mine_small() -> None:
    r = mine_files([A])
    assert (r.parsed, r.unparsed, len(r.clusters)) == (9, 1, 4)
    assert [(c.level, c.template, c.count) for c in r.clusters] == [
        ("INFO", "user <NUM> logged in from <IP>", 3),
        ("ERROR", "db timeout after <NUM> s on shard <NUM>", 3),
        ("WARN", "cache miss <*> region <*>", 2),
        ("INFO", "user <NUM> logged out", 1),
    ]
    assert r.levels == {"DEBUG": 0, "INFO": 4, "WARN": 2, "ERROR": 3}
    assert r.peak == ("2025-03-10T10:00Z", 2)
    assert r.headline() == "9 parsed lines, 1 unparsed, 4 templates. Top: user <NUM> logged in from <IP> (3)."
    first = r.clusters[0]
    assert first.first_seen.strftime("%H:%M:%S") == "10:00:00"
    assert first.last_seen.strftime("%H:%M:%S") == "10:02:30"


def test_boundary_threshold() -> None:
    assert len(mine_files([A], 0.61).clusters) == 5
    assert len(mine_files([A], 0.6).clusters) == 4


def test_two_files_one_stream() -> None:
    assert mine_files([A, B]).parsed == 15


def test_diff_categories() -> None:
    rows = diff_results(mine_files([A]), mine_files([B]))
    assert [r.category for r in rows] == ["NEW", "SPIKE", "GONE", "GONE", "DROP"]
    assert rows[0].template == "disk full on volume /dev/sda1"
    spike = rows[1]
    assert (spike.count_a, spike.count_b) == (3, 4)
    assert round(spike.share_a, 4) == 0.3333 and round(spike.share_b, 4) == 0.6667


def test_diff_self_is_stable() -> None:
    assert {r.category for r in diff_results(mine_files([A]), mine_files([A]))} == {"STABLE"}


def test_gate_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["diff", str(A), str(B), "--fail-on-new-error"]) == 3
    assert main(["diff", str(A), str(A), "--fail-on-new-error"]) == 0
    capsys.readouterr()


@pytest.mark.parametrize("bad", [["--threshold", "0"], ["--threshold", "1.5"], ["--top", "0"]])
def test_usage_errors(bad: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["mine", str(A), *bad]) == 2
    capsys.readouterr()


def test_out_and_out_dir_conflict(tmp_path: Path) -> None:
    assert main(["mine", str(A), "--out", str(tmp_path / "x"), "--out-dir", str(tmp_path)]) == 2


def test_threshold_one_valid(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["mine", str(A), "--threshold", "1"]) == 0
    capsys.readouterr()


def test_data_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    empty = tmp_path / "empty.log"
    empty.write_text("")
    junk = tmp_path / "junk.log"
    junk.write_text("hello\ninfo lower case\n")
    assert main(["mine", str(empty)]) == 1
    assert main(["validate", str(junk)]) == 1
    assert main(["mine", str(tmp_path / "missing.log")]) == 1
    capsys.readouterr()


def test_offset_bom_crlf_and_bad_utf8(tmp_path: Path) -> None:
    p = tmp_path / "x.log"
    p.write_bytes(b"\xef\xbb\xbf2025-03-10T12:00:00+02:00 INFO ok \xff here\r\n")
    r = mine_files([p])
    assert r.parsed == 1
    assert r.clusters[0].first_seen.strftime("%H:%M:%S") == "10:00:00"
    assert "\ufffd" in r.clusters[0].template


def test_bom_crlf_equals_a(tmp_path: Path) -> None:
    p = tmp_path / "a.log"
    p.write_bytes(b"\xef\xbb\xbf" + A.read_bytes().replace(b"\n", b"\r\n"))
    assert [(c.template, c.count) for c in mine_files([p]).clusters] == [
        (c.template, c.count) for c in mine_files([A]).clusters
    ]


def test_truncation(tmp_path: Path) -> None:
    p = tmp_path / "long.log"
    p.write_text("2025-03-10T10:00:00Z INFO " + " ".join(f"w{i}x" for i in range(250)) + "\n")
    r = mine_files([p])
    assert r.truncated == 1 and len(r.clusters[0].tokens) == 200


def test_cli_outputs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["mine", str(A), "--out-dir", str(tmp_path), "--formats", "md,json,csv"]) == 0
    assert {p.name for p in tmp_path.iterdir()} == {"report.md", "report.json", "report.csv"}
    assert main(["mask", "10.0.0.1", "id=42"]) == 0
    assert "id=42 -> id=<NUM>" in capsys.readouterr().out
    assert main(["mine", str(A), "--format", "json", "--top", "1"]) == 0
    assert main(["diff", str(A), str(B), "--format", "md"]) == 0
    assert main(["diff", str(A), str(B), "--format", "csv"]) == 0
    capsys.readouterr()
