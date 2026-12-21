from pathlib import Path

import pandas as pd

from ccrisk import mine


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


JS = """function check(a, b) {
  if (a && b) { return 1; }
  for (const x of a) { if (x) { return 2; } }
  return a ? 3 : 4;
}
"""
PHP = """<?php
function check(?array $a, $b) {
    if ($a && $b) { return 1; }
    foreach ($a as $x) { if ($x) { return 2; } }
    return $a ?? 0;
}
"""


def test_iter_files_keeps_project_language_and_skips_excluded(tmp_path):
    _write(tmp_path / "src" / "a.php", PHP)
    _write(tmp_path / "src" / "ui.js", JS)                       # wrong language for a PHP project
    _write(tmp_path / "src" / "Bundled" / "lib.php", PHP)       # listed in `exclude`
    _write(tmp_path / "src" / "vendor" / "dep.php", PHP)        # excluded directory name
    _write(tmp_path / "src" / "ThirdParty" / "kint.php", PHP)   # excluded directory name
    _write(tmp_path / "src" / "tests" / "t.php", PHP)
    found = [p.relative_to(tmp_path).as_posix() for p in
             mine.iter_files(tmp_path, ["src"], "PHP", exclude=["src/Bundled"])]
    assert found == ["src/a.php"]


def test_analyze_file_ids_are_unique_and_cc_matches_rule(tmp_path):
    two_on_one_line = "var f = [function (a) { return a ? 1 : 2; }, function (b) { return b; }];\n"
    _write(tmp_path / "x.js", JS + two_on_one_line)
    rows, file_row, sources = mine.analyze_file((str(tmp_path / "x.js"), str(tmp_path), "demo", "JavaScript"))
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids)) == len(sources)
    check = next(r for r in rows if r["function"] == "check")
    assert check["ccn"] == 6 and check["decision_tokens"] + 1 == check["ccn"]
    assert file_row["n_functions"] >= 3


def test_php_nullable_type_and_coalesce_are_not_decisions(tmp_path):
    _write(tmp_path / "a.php", PHP)
    rows, _, _ = mine.analyze_file((str(tmp_path / "a.php"), str(tmp_path), "demo", "PHP"))
    (row,) = rows
    assert row["decision_tokens"] == 4           # if, &&, foreach, if
    assert row["lizard_extra_tokens"] == 1       # Lizard also counts the ? of ?array
    assert row["ccn"] == row["decision_tokens"] + row["lizard_extra_tokens"] + 1


def test_functions_on_one_line_are_not_treated_as_duplicates():
    df = pd.DataFrame({"project": "p", "file": ["a.js", "a.js", "b.js", "a.js"],
                       "start_line": [3, 3, 9, 5], "end_line": [3, 3, 9, 5],
                       "src_hash": ["h", "h", "h", "k"], "id": list("wxyz")})
    assert list(mine.drop_duplicates(df)["id"]) == ["w", "x", "z"]   # the copy in b.js goes


def test_extract_local_writes_metrics_without_source(tmp_path):
    _write(tmp_path / "code" / "a.php", PHP)
    _write(tmp_path / "code" / "b.js", JS)
    out = tmp_path / "metrics.csv"
    mine.extract_local(str(tmp_path / "code"), str(out), jobs=1)
    df = pd.read_csv(out)
    assert set(df["language"]) == {"JavaScript", "PHP"}
    assert "code" not in df.columns and {"nloc", "ccn", "risk"} <= set(df.columns)
