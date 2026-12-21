"""Clone the pinned open-source projects and extract function-level metrics.

Outputs
  data/functions.csv          one row per function (metrics + risk label)
  data/files.csv              one row per source file (file-level aggregates, for the
                              De Silva-style program-level correlation)
  data/projects.csv           project, version, commit, size
  data/interim/sources.jsonl.gz   comment-free function source, for the text model
                              (regenerable; not committed because of mixed licences)

Usage: python -m ccrisk.mine [--projects express,slim] [--jobs 8]
       python -m ccrisk.mine --local /path/to/private/code --output private_metrics.csv
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import lizard
import pandas as pd
import yaml

from . import config
from .halstead import analyze_source, default_parameters
from .metrics import maintainability_index, risk_level

MINIFIED_NAME = re.compile(r"(\.min\.js|-min\.js|\.bundle\.js|\.pack\.js)$", re.I)


LOCATION = ["project", "file", "start_line", "end_line"]


def drop_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Keep one copy of each function whose comment-free, whitespace-normalised source occurs
    more than once. Functions that Lizard reports at the same location (several callbacks on one
    line) share their source text but are different functions, so they are all kept."""
    first = df.groupby("src_hash")[LOCATION].transform("first")
    return df[(df[LOCATION] == first).all(axis=1)].reset_index(drop=True)


def load_projects(selected: list[str] | None = None) -> list[dict]:
    projects = yaml.safe_load(config.CONFIG.read_text())["projects"]
    return [p for p in projects if not selected or p["name"] in selected]


def clone(project: dict) -> tuple[Path, str]:
    dest = config.INTERIM / "repos" / project["name"]
    if not (dest / ".git").exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--depth", "1", "--branch", project["tag"], "--quiet",
                        f"https://github.com/{project['repo']}.git", str(dest)], check=True)
    sha = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"], capture_output=True,
                         text=True, check=True).stdout.strip()
    return dest, sha


def iter_files(root: Path, include: list[str], language: str, exclude: list[str] | None = None):
    """Yield the production source files of one project.

    Only files written in the project's study language are kept (WordPress, a PHP project, also
    ships vendored jQuery/TinyMCE/Backbone bundles that must not be counted as its code), and
    the paths listed under `exclude` in projects.yaml (bundled third-party libraries) are skipped.
    """
    excluded = tuple(e.rstrip("/") for e in (exclude or []))

    def wanted(path: Path) -> bool:
        rel = path.relative_to(root).as_posix()
        return (config.EXTENSIONS.get(path.suffix.lower()) == language and not MINIFIED_NAME.search(path.name)
                and not any(rel == e or rel.startswith(e + "/") for e in excluded))

    for entry in include:
        target = root / entry
        if target.is_file():
            if wanted(target):
                yield target
            continue
        if not target.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(target):
            rel = Path(dirpath).relative_to(root).as_posix().lower()
            dirnames[:] = sorted(d for d in dirnames if d.lower() not in config.EXCLUDED_DIRS
                                 and not d.startswith(".") and f"{rel}/{d.lower()}" not in config.EXCLUDED_DIRS)
            for fn in sorted(filenames):
                if wanted(Path(dirpath) / fn):
                    yield Path(dirpath) / fn


def looks_generated(text: str) -> bool:
    lines = text.splitlines()
    if not lines:
        return True
    lengths = [len(x) for x in lines]
    return max(lengths) > 1000 or sum(lengths) / len(lengths) > 150


def analyze_file(args: tuple) -> tuple[list[dict], dict | None, list[dict]]:
    path, root, project, language = args
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    rel = Path(path).relative_to(root).as_posix()
    if looks_generated(text):
        return [], None, []
    info = lizard.analyze_file.analyze_source_code(rel, text)
    lines = text.splitlines()
    rows, sources = [], []
    funcs = info.function_list
    seen_ids: dict[str, int] = {}
    for fn in funcs:
        # Lizard attributes the decisions of nested functions to the nested function, so their
        # bodies are removed from the outer function's source (the first line is kept because it
        # usually also holds outer code, e.g. `app.get(path, function (req, res) {`).
        skip: set[int] = set()
        for g in funcs:
            if g is not fn and fn.start_line <= g.start_line and g.end_line <= fn.end_line \
                    and (g.start_line, g.end_line) != (fn.start_line, fn.end_line):
                skip.update(range(g.start_line + 1, g.end_line + 1))
        src = "\n".join(lines[i - 1] for i in range(fn.start_line, fn.end_line + 1)
                        if i not in skip and i - 1 < len(lines))
        if "{" not in src and "=>" not in src:      # abstract/interface declarations without a body
            continue
        lex = analyze_source(src, language)
        # tokens Lizard counts as decisions although they are not: PHP nullable types and
        # keyword-named methods, JavaScript default parameter values
        lizard_extra = lex.lizard_extra + (default_parameters(src) if language == "JavaScript" else 0)
        nloc = max(fn.nloc, 1)
        comment_pct = 100.0 * lex.comment_lines / nloc
        # several functions can start on the same line (e.g. two callbacks), so the id carries
        # the end line and, if still ambiguous, a counter
        fid = f"{project}:{rel}:{fn.start_line}-{fn.end_line}"
        seen_ids[fid] = seen_ids.get(fid, 0) + 1
        if seen_ids[fid] > 1:
            fid = f"{fid}#{seen_ids[fid]}"
        norm = re.sub(r"\s+", " ", lex.code).strip()
        rows.append({
            "id": fid, "project": project, "language": language, "file": rel,
            "function": fn.name, "start_line": fn.start_line, "end_line": fn.end_line,
            "nloc": fn.nloc, "ccn": fn.cyclomatic_complexity, "token_count": fn.token_count,
            "parameter_count": fn.parameter_count, "length": fn.end_line - fn.start_line + 1,
            "halstead_n1": lex.n1, "halstead_n2": lex.n2, "halstead_N1": lex.N1, "halstead_N2": lex.N2,
            "halstead_volume": round(lex.volume, 3), "halstead_difficulty": round(lex.difficulty, 3),
            "halstead_effort": round(lex.effort, 3), "comment_lines": lex.comment_lines,
            "mi": round(maintainability_index(lex.volume, fn.cyclomatic_complexity, nloc, comment_pct), 3),
            "decision_tokens": lex.decisions, "lizard_extra_tokens": lizard_extra,
            "risk": risk_level(fn.cyclomatic_complexity),
            "src_hash": hashlib.sha1(norm.encode()).hexdigest(),
        })
        sources.append({"id": fid, "code": lex.code})
    file_lex = analyze_source(text, language, html_first=True)
    file_nloc = max(info.nloc, 1)
    ccn_total = sum(f.cyclomatic_complexity for f in info.function_list)
    file_row = {
        "project": project, "language": language, "file": rel, "nloc": info.nloc,
        "n_functions": len(info.function_list), "ccn_total": ccn_total,
        "halstead_volume": round(file_lex.volume, 3), "comment_lines": file_lex.comment_lines,
        "mi": round(maintainability_index(file_lex.volume, ccn_total, file_nloc,
                                          100.0 * file_lex.comment_lines / file_nloc), 3),
    }
    return rows, file_row, sources


def extract_local(path: str, output: str, jobs: int = 2) -> pd.DataFrame:
    """Extract the same function metrics from a local (e.g. proprietary) code base.

    Nothing is cloned and no source text is written: the output CSV holds metrics only, so it
    can be fed to the synthetic twin (python -m ccrisk.synthetic fit) on the same machine.
    """
    root = Path(path).resolve()
    rows = []
    for language in sorted(set(config.EXTENSIONS.values())):
        files = list(iter_files(root, ["."], language))
        tasks = [(str(f), str(root), root.name, language) for f in files]
        with ProcessPoolExecutor(max_workers=jobs) as ex:
            for res in ex.map(analyze_file, tasks, chunksize=8):
                rows += res[0]
    df = pd.DataFrame(rows)
    if df.empty:
        raise SystemExit(f"no JavaScript or PHP functions found under {root}")
    keep = ["language", "file", "function", "nloc", "ccn", "token_count", "parameter_count", "length",
            "halstead_volume", "comment_lines", "mi", "risk"]
    df = drop_duplicates(df)[keep]
    df.to_csv(output, index=False)
    print(f"{len(df)} functions written to {output} (metrics only, no source code)")
    return df


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--projects", help="comma-separated subset of project names")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--local", metavar="DIR", help="analyse a local code base instead of the study corpus")
    ap.add_argument("--output", default="private_metrics.csv", help="output CSV for --local")
    args = ap.parse_args(argv)
    if args.local:
        extract_local(args.local, args.output, args.jobs)
        return
    selected = args.projects.split(",") if args.projects else None
    config.DATA.mkdir(parents=True, exist_ok=True)
    all_rows, file_rows, project_rows, all_sources = [], [], [], []
    for p in load_projects(selected):
        root, sha = clone(p)
        files = list(iter_files(root, p["include"], p["language"], p.get("exclude")))
        tasks = [(str(f), str(root), p["name"], p["language"]) for f in files]
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            results = list(ex.map(analyze_file, tasks, chunksize=8))
        rows = [r for res in results for r in res[0]]
        frows = [res[1] for res in results if res[1]]
        all_rows += rows
        file_rows += frows
        all_sources += [s for res in results for s in res[2]]
        project_rows.append({"project": p["name"], "repo": p["repo"], "version": p["tag"], "commit": sha,
                             "language": p["language"], "domain": p["domain"], "license": p["license"],
                             "files_analysed": len(frows), "files_skipped_generated": len(files) - len(frows),
                             "functions_raw": len(rows), "kloc": round(sum(f["nloc"] for f in frows) / 1000, 1)})
        print(f"{p['name']:12s} {sha[:10]} files={len(frows):5d} functions={len(rows):6d}", flush=True)

    df = pd.DataFrame(all_rows)
    before = len(df)
    df = drop_duplicates(df)
    kept = set(df["id"])
    proj = pd.DataFrame(project_rows)
    proj["functions"] = proj["project"].map(df["project"].value_counts()).fillna(0).astype(int)
    df.to_csv(config.DATA / "functions.csv", index=False)
    pd.DataFrame(file_rows).to_csv(config.DATA / "files.csv", index=False)
    proj.to_csv(config.DATA / "projects.csv", index=False)
    config.INTERIM.mkdir(parents=True, exist_ok=True)
    assert df["id"].is_unique, "function ids must be unique"
    with gzip.open(config.INTERIM / "sources.jsonl.gz", "wt", encoding="utf-8") as fh:
        for s in all_sources:
            if s["id"] in kept:
                fh.write(json.dumps(s) + "\n")
    print(f"functions: {before} raw, {len(df)} after removing {before - len(df)} duplicates")


if __name__ == "__main__":
    main()
