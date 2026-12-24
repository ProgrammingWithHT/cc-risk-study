"""Choose where the five page-wide figures and tables sit in the text, so that no page is left with
half-empty columns above a float and no float overlaps text. Writes placement.json for build_ijeet.py.

Word cannot float a page-wide figure the way LaTeX does: it is a one-column block between two-column
parts. If it does not fit on the page where it falls, it moves to the next page and leaves the
columns above it short. For each float in turn this script renders the paper with the float at
nearby positions (LibreOffice, whose fonts match Word's metrics), measures the empty space at the
bottom of every column, and keeps the best position. Only positions change, never content.
Run it after the text changes: python paper/ijeet/place_floats.py (needs pdfplumber and LibreOffice).
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pdfplumber

WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
import build_ijeet as M  # noqa: E402

SOFFICE = shlex.split(os.environ.get("SOFFICE", "soffice"))   # LibreOffice
TMP = M.B.BUILD / "placing"                    # scratch files (git-ignored)
TOP, BOTTOM, MID = 50.4, 741.6, 306.0          # text area of the template (pt)
GAP_OK = 40.0                                   # empty space at a column bottom that is tolerated (pt)
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}


def render(paths: list[Path]) -> None:
    subprocess.run([*SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", str(TMP), *map(str, paths)],
                   check=True, capture_output=True, timeout=600)


def analyse(pdf_path: Path) -> dict:
    """Per page: lowest content in each column, overlaps of text with pictures, float positions."""
    pages, floats = [], {}
    with pdfplumber.open(pdf_path) as pdf:
        for n, p in enumerate(pdf.pages, 1):
            words = [w for w in p.extract_words(extra_attrs=["size"])
                     if w["top"] >= TOP - 3 and w["bottom"] <= BOTTOM + 3]
            images = [i for i in p.images if i["top"] >= TOP - 3 and i["bottom"] <= BOTTOM + 3]
            rules = [ln for ln in list(p.lines) + list(p.rects)
                     if ln["top"] >= TOP - 3 and ln["bottom"] <= BOTTOM + 3 and (ln["x1"] - ln["x0"]) > 20]
            left = right = TOP
            for e in words + images + rules:
                if e["x1"] <= MID + 2:
                    left = max(left, e["bottom"])
                elif e["x0"] >= MID - 2:
                    right = max(right, e["bottom"])
                else:
                    left, right = max(left, e["bottom"]), max(right, e["bottom"])
            overlaps = 0
            for w in words:
                area = (w["x1"] - w["x0"]) * (w["bottom"] - w["top"])
                for i in images:
                    ox = min(w["x1"], i["x1"]) - max(w["x0"], i["x0"])
                    oy = min(w["bottom"], i["bottom"]) - max(w["top"], i["top"])
                    if ox > 0 and oy > 0 and ox * oy > 0.3 * area:
                        overlaps += 1
                        break
            # floats: captions "Fig. N." and titles "TABLE N" set in 8 pt
            for k, w in enumerate(words[:-1]):
                nxt = words[k + 1]
                if w["text"] == "Fig." and w["size"] < 9 and re.fullmatch(r"\d+\.", nxt["text"]):
                    num = nxt["text"][:-1]
                    above = [i for i in images if i["bottom"] <= w["top"] + 2 and w["top"] - i["bottom"] < 40]
                    floats[f"figure {num}"] = dict(page=n, top=min([i["top"] for i in above], default=w["top"]),
                                                   bottom=w["top"] + 22, split=not above)
                elif w["text"].upper() == "TABLE" and w["size"] < 9 and nxt["text"].upper() in ROMAN:
                    num = nxt["text"].upper()
                    below = [r for r in rules if r["top"] > w["top"] and (r["x1"] - r["x0"]) > 400]
                    floats[f"table {num}"] = dict(page=n, top=w["top"],
                                                  bottom=max([r["bottom"] for r in below], default=w["top"] + 30),
                                                  split=False)
            pages.append(dict(left=left, right=right, overlaps=overlaps))
    return dict(pages=pages, floats=floats)


def score(rep: dict, key: str) -> tuple[float, dict]:
    """Empty column space above and around float `key` (pages up to its page), overlaps, fragility."""
    f = rep["floats"].get(key)
    if f is None:
        return 1e6, {}
    last = len(rep["pages"])
    gaps = 0.0
    for n, pg in enumerate(rep["pages"][: f["page"]], 1):
        if n == last:
            break
        for col in ("left", "right"):
            gaps += max(0.0, BOTTOM - pg[col] - GAP_OK)
    overlaps = sum(pg["overlaps"] for pg in rep["pages"][: f["page"] + 1])
    slack = BOTTOM - f["bottom"]
    s = gaps + 1000 * overlaps + (500 if f["split"] else 0) + max(0.0, 25 - slack)
    return s, dict(page=f["page"], gaps=round(gaps), overlaps=overlaps, slack=round(slack))


def candidates(key: str, flow: list[dict], default: int, lo: int, hi: int) -> list[int]:
    kind, num = key.split()
    end = next(k for k, b in enumerate(flow) if b["type"] == "section" and b.get("num") is None)

    def idx(n):
        for k, b in enumerate(flow):
            if b["type"] == kind and b.get("num") == n:
                return k
        return None
    if kind == "figure":
        prev_i, next_i = idx(str(int(num) - 1)), idx(str(int(num) + 1))
    else:
        inv = {v: k for k, v in ROMAN.items()}
        prev_i, next_i = idx(inv.get(ROMAN[num] - 1)), idx(inv.get(ROMAN[num] + 1))
    out = []
    for p in range(default - 4, default + 7):
        if not (max(1, lo) <= p <= min(end, hi)):
            continue
        if flow[p - 1]["type"] in ("section", "subsection"):
            continue                                   # never split a heading from its text
        if prev_i is not None and p <= prev_i:
            continue                                   # keep figure/table numbers in reading order
        if next_i is not None and p > next_i:
            continue
        out.append(p)
    return sorted(out, key=lambda p: (abs(p - default), p < default))


def main() -> None:
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir()
    P = M.prepare()
    flow, floats = P["flow"], P["floats"]
    keys = [k for k, _, _ in floats]
    default = {k: d for k, _, d in floats}
    placement = dict(default)
    for n, key in enumerate(keys):
        lo = placement[keys[n - 1]] if n else 1
        hi = default[keys[n + 1]] if n + 1 < len(keys) else len(flow)
        cands = candidates(key, flow, default[key], lo, hi)
        paths = []
        for p in cands:
            trial = {**placement, key: p}
            path = TMP / f"{key.replace(' ', '_')}_{p}.docx"
            M.build(trial, path)
            paths.append(path)
        render(paths)
        results = []
        for p, path in zip(cands, paths):
            s, info = score(analyse(path.with_suffix(".pdf")), key)
            tie = abs(p - default[key]) * 2 + (3 if p < default[key] else 0)
            results.append((s + tie, p, info))
        results.sort(key=lambda r: r[0])
        best = results[0]
        placement[key] = best[1]
        print(f"{key:10} default {default[key]:3} -> {best[1]:3}  score {best[0]:7.1f} {best[2]}")
        for r in results[1:4]:
            print(f"{'':10}   also {r[1]:3}  score {r[0]:7.1f} {r[2]}")
    (WORK / "placement.json").write_text(json.dumps(placement, indent=1))
    # final check of the whole document
    path = TMP / "final.docx"
    M.build(placement, path)
    render([path])
    rep = analyse(path.with_suffix(".pdf"))
    print("pages", len(rep["pages"]))
    for n, pg in enumerate(rep["pages"], 1):
        gl, gr = BOTTOM - pg["left"], BOTTOM - pg["right"]
        flag = " <-- gap" if n < len(rep["pages"]) and max(gl, gr) > GAP_OK else ""
        print(f"  page {n:2}: empty at bottom left {gl:5.0f} pt, right {gr:5.0f} pt, overlaps {pg['overlaps']}{flag}")
    for k, f in rep["floats"].items():
        if k in keys:
            print(" ", k, f)


if __name__ == "__main__":
    main()
