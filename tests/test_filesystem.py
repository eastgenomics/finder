import sys

import pytest

import find_and_copy_xlsx_filesystem as finder

# Real workbook names from the HaemOnc share, and Clarity [Specimen Identifier] values
WORKBOOKS = [
    "145700001-26201K0011-26TULIP101-5877-F-AB.xlsx",
    "145700002-26202K0022-26TULIP101-5877-F-CDE.xlsx",
    "145700003-26203K0033-26TULIP101-5877-M-FG_Jane_Doe.xlsx",
    "145700004-26204Z0044-26TULIP101-5877-M-HI.xlsx",
]


def run_finder(monkeypatch, tmp_path, identifier_lines, *extra):
    ids = tmp_path / "identifiers.txt"
    ids.write_text("\n".join(identifier_lines) + "\n")
    target = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", [
        "finder", "--identifiers", str(ids), "--source", str(tmp_path / "share"),
        "--target", str(target), *extra,
    ])
    finder.main()
    return target


@pytest.fixture
def share(tmp_path):
    run = tmp_path / "share" / "002_260107_A01295_0667_AHHMYLDRX7_MYE"
    run.mkdir(parents=True)
    for name in WORKBOOKS:
        (run / name).write_text("workbook")
    return run


def test_parse_identifiers_clarity_format():
    lines = ["SP-26301K0013\n", "  SP-26204Z0044  \n", "\n", "26205K0055\n", "SP-\n"]
    identifiers, ignored = finder.parse_identifiers(lines)
    assert identifiers == {"26301K0013", "26204Z0044"}
    assert ignored == ["26205K0055", "SP-"]


@pytest.mark.parametrize("stem, expected", [
    ("145700001-26201K0011-26TULIP101-5877-F-AB", "26201K0011"),
    ("145700003-26203K0033-26TULIP101-5877-M-FG_Jane_Doe", "26203K0033"),
    ("145700001-26201K0011", "26201K0011"),
    ("nohyphen", None),
    ("145700001--26TULIP101", None),
])
def test_sample_code_from_stem(stem, expected):
    assert finder.sample_code_from_stem(stem) == expected


def test_clarity_identifiers_copy_matching_workbooks(monkeypatch, tmp_path, share, capsys):
    target = run_finder(monkeypatch, tmp_path, [
        "SP-26201K0011", "SP-26203K0033", "SP-26204Z0044", "SP-26205K0055",
    ])
    assert sorted(p.name for p in target.iterdir()) == sorted(
        [WORKBOOKS[0], WORKBOOKS[2], WORKBOOKS[3]])
    out = capsys.readouterr().out
    assert "1 identifier(s) had NO matches:\n  26205K0055" in out


def test_dry_run_copies_nothing(monkeypatch, tmp_path, share, capsys):
    target = run_finder(monkeypatch, tmp_path, ["SP-26201K0011"], "--dry-run")
    assert not target.exists()
    assert f"WOULD COPY {WORKBOOKS[0]} (26201K0011)" in capsys.readouterr().out


def test_lock_file_next_to_workbook_is_ignored(monkeypatch, tmp_path, share, capsys):
    (share / ("~$" + WORKBOOKS[0])).write_text("lock")
    target = run_finder(monkeypatch, tmp_path, ["SP-26201K0011"])
    assert [p.name for p in target.iterdir()] == [WORKBOOKS[0]]
    out = capsys.readouterr().out
    assert "SKIP" not in out
    assert "Ignored 1 Excel lock file(s)" in out


def test_lone_lock_file_is_never_copied(monkeypatch, tmp_path, share, capsys):
    (share / "~$145799999-26299K0099-26TULIP101-5877-F-ZZ.xlsx").write_text("lock")
    target = run_finder(monkeypatch, tmp_path, ["SP-26299K0099"])
    assert list(target.iterdir()) == []
    assert "26299K0099" in capsys.readouterr().out.split("had NO matches:")[1]


def test_sample_in_two_folders_is_skipped(monkeypatch, tmp_path, share, capsys):
    other = tmp_path / "share" / "002_260201_A01295_0700_BHHXXXXXX_MYE"
    other.mkdir()
    (other / WORKBOOKS[0]).write_text("workbook")
    target = run_finder(monkeypatch, tmp_path, ["SP-26201K0011"])
    assert list(target.iterdir()) == []
    assert "SKIP 26201K0011: found in multiple folders" in capsys.readouterr().out


def test_identifier_lines_without_hyphen_are_reported(monkeypatch, tmp_path, share, capsys):
    run_finder(monkeypatch, tmp_path, ["26201K0011"], "--dry-run")
    out = capsys.readouterr().out
    assert "Loaded 0 identifiers" in out
    assert "Ignored 1 line(s) not of the form <prefix>-<lab number>" in out
