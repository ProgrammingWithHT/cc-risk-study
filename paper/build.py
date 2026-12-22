"""Build the manuscript in IEEE two-column format, as LaTeX and as Word, from paper/manuscript.md.

    python paper/build.py            # writes paper/latex/main.tex, paper/build/blocks.json,
                                     # paper/word/manuscript.docx (needs node + docx, pandoc)
    python paper/build.py --pdf      # also compiles paper/latex/main.pdf (needs pdflatex)

Numbers in the text are written as {{name}} and filled from results/summary.json by
paper/values.py, so the manuscript always matches the analysis outputs. Markdown subset:

  ---  front matter (title, authors, affiliation, thanks)  ---
  ::: abstract / ::: keywords ... :::     abstract and index terms
  # Section / ## Subsection               numbered automatically (I, II / A, B)
  **bold**, *italic*, `code`, $math$      inline formatting
  [@key; @key2]                           citations, numbered in order of first use
  @fig:x, @tab:x, (@eq:x)                 cross-references ("Fig. 3", "Table II", "(2)")
  $$ latex $$ {#eq:label}                 display equation (one line)
  ![Caption](name){#fig:label width=column|page}
  Table: Caption {#tab:label width=column|page cols=lrr widths=3,1,1 [align=lrr]}
                                          (cols is the LaTeX column spec, e.g. P{3cm} for a
                                          wrapping column; align gives Word's l/c/r per column)
  | markdown | table |   (a row "| _Group_ | | |" becomes a spanning group label)
  Note: table note
  [@key]: reference text                  reference list (under # References)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from values import compute_values  # noqa: E402

FIG_SRC = ROOT / "results" / "figures"
BUILD = HERE / "build"
LATEX = HERE / "latex"
WORD = HERE / "word"


# ------------------------------------------------------------------------------------ helpers
def roman(n: int) -> str:
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out, n = out + s, n - v
    return out


def parse_attrs(s: str) -> dict:
    out = {}
    for m in re.finditer(r'(#[\w:-]+)|(\w+)=("[^"]*"|\S+)', s):
        if m.group(1):
            out["id"] = m.group(1)[1:]
        else:
            out[m.group(2)] = m.group(3).strip('"')
    return out


# ------------------------------------------------------------------------------------ parsing
def parse(md: str) -> dict:
    lines = md.split("\n")
    doc = {"meta": {}, "abstract": "", "keywords": "", "blocks": [], "refs": {}}
    i = 0
    if lines[0].strip() == "---":
        i = 1
        while lines[i].strip() != "---":
            k, v = lines[i].split(":", 1)
            doc["meta"][k.strip()] = v.strip()
            i += 1
        i += 1
    blocks = doc["blocks"]
    para: list[str] = []

    def flush():
        if para:
            blocks.append({"type": "para", "text": " ".join(para)})
            para.clear()

    in_refs = False
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith("::: "):
            flush()
            kind = s[4:].strip()
            j = i + 1
            buf = []
            while lines[j].strip() != ":::":
                buf.append(lines[j].strip())
                j += 1
            doc[kind] = " ".join(x for x in buf if x)
            i = j + 1
            continue
        if line.startswith("# "):
            flush()
            title = line[2:].strip()
            if title == "References":
                in_refs = True
            else:
                blocks.append({"type": "section", "title": title,
                               "numbered": not title.startswith("*")})
                if title.startswith("*"):
                    blocks[-1]["title"] = title.strip("*")
            i += 1
            continue
        if in_refs:
            m = re.match(r"\[@([\w-]+)\]:\s*(.*)", s)
            if m:
                doc["refs"][m.group(1)] = m.group(2)
            i += 1
            continue
        if line.startswith("## "):
            flush()
            blocks.append({"type": "subsection", "title": line[3:].strip()})
            i += 1
            continue
        if s.startswith("$$"):
            flush()
            m = re.match(r"\$\$(.*)\$\$\s*\{#(eq:[\w-]+)\}", s)
            eq = {"type": "equation", "latex": m.group(1).strip(), "id": m.group(2)}
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("Word: $$"):
                eq["word_latex"] = lines[i + 1].strip()[len("Word: $$"):].rstrip("$ ").strip()
                i += 1
            blocks.append(eq)
            i += 1
            continue
        if s.startswith("!["):
            flush()
            m = re.match(r"!\[(.*)\]\(([\w.-]+)\)\{(.*)\}$", s)
            a = parse_attrs(m.group(3))
            blocks.append({"type": "figure", "caption": m.group(1), "file": m.group(2), "id": a["id"],
                           "width": a.get("width", "column"), "scale": float(a.get("scale", 1.0))})
            i += 1
            continue
        if s.startswith("Table:"):
            flush()
            m = re.match(r"Table:\s*(.*?)\s*\{(.*)\}$", s)
            a = parse_attrs(m.group(2))
            j = i + 1
            while not lines[j].strip():
                j += 1
            rows = []
            while j < len(lines) and lines[j].strip().startswith("|"):
                cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    rows.append(cells)
                j += 1
            note = None
            k = j
            while k < len(lines) and not lines[k].strip():
                k += 1
            if k < len(lines) and lines[k].strip().startswith("Note:"):
                note = lines[k].strip()[5:].strip()
                j = k + 1
            ncol = len(rows[0])
            widths = [float(w) for w in a.get("widths", ",".join(["1"] * ncol)).split(",")]
            blocks.append({"type": "table", "caption": m.group(1), "id": a["id"], "width": a.get("width", "column"),
                           "cols": a.get("cols", "l" + "c" * (ncol - 1)), "widths": widths,
                           "header": rows[0], "rows": rows[1:], "note": note,
                           "size": a.get("size", "footnotesize"), "sep": a.get("sep", "4pt"),
                           "align": a.get("align"), "stretch": a.get("stretch")})
            i = j
            continue
        if s.startswith("- "):
            flush()
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                item = [lines[i][2:].strip()]
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip():
                    item.append(lines[i].strip())
                    i += 1
                items.append(" ".join(item))
            blocks.append({"type": "bullets", "items": items})
            continue
        if re.match(r"\d+\. ", s):
            flush()
            items = []
            while i < len(lines) and re.match(r"\d+\. ", lines[i]):
                item = [re.sub(r"^\d+\.\s+", "", lines[i].strip())]
                i += 1
                while i < len(lines) and lines[i].startswith("   ") and lines[i].strip():
                    item.append(lines[i].strip())
                    i += 1
                items.append(" ".join(item))
            blocks.append({"type": "numbered", "items": items})
            continue
        if not s:
            flush()
            i += 1
            continue
        para.append(s)
        i += 1
    flush()
    return doc


# ------------------------------------------------------------------------------------ numbering
def number(doc: dict) -> dict:
    """Assign numbers to sections, figures, tables, equations and citations (IEEE order)."""
    nums = {}
    sec = sub = 0
    fig = tab = eq = 0
    for b in doc["blocks"]:
        if b["type"] == "section" and b["numbered"]:
            sec, sub = sec + 1, 0
            b["num"] = roman(sec)
        elif b["type"] == "subsection":
            sub += 1
            b["num"] = chr(64 + sub)
        elif b["type"] == "figure":
            fig += 1
            b["num"] = str(fig)
            nums[b["id"]] = str(fig)
        elif b["type"] == "table":
            tab += 1
            b["num"] = roman(tab)
            nums[b["id"]] = roman(tab)
        elif b["type"] == "equation":
            eq += 1
            b["num"] = str(eq)
            nums[b["id"]] = str(eq)
    # citations in order of first appearance
    order: list[str] = []
    text = json.dumps([doc["abstract"]] + doc["blocks"])
    for m in re.finditer(r"\[(@[\w-]+(?:;\s*@[\w-]+)*)\]", text):
        for key in re.findall(r"@([\w-]+)", m.group(1)):
            if key not in order:
                order.append(key)
    missing = [k for k in order if k not in doc["refs"]]
    if missing:
        raise SystemExit(f"undefined citations: {missing}")
    unused = [k for k in doc["refs"] if k not in order]
    if unused:
        print("warning: references never cited:", unused)
    doc["cite_order"] = order
    doc["cite_num"] = {k: n + 1 for n, k in enumerate(order)}
    doc["xref"] = nums
    return doc


# ------------------------------------------------------------------------------------ inline
INLINE = re.compile(
    r"(?P<cite>\[(?P<keys>@[\w-]+(?:;\s*@[\w-]+)*)\])"
    r"|(?P<xref>@(?P<xk>(?:fig|tab|eq):[\w-]+))"
    r"|(?P<math>\$(?P<mt>[^$]+)\$)"
    r"|(?P<bold>\*\*(?P<bt>.+?)\*\*)"
    r"|(?P<ital>(?<![\w*])\*(?P<it>[^*\s][^*]*?)\*(?![\w*]))"
    r"|(?P<code>`(?P<ct>[^`]+)`)"
    r"|(?P<doi>doi:\s*(?P<dv>10\.\d{4,9}/\S+?)(?=[.,;]?(?:\s|$)))"
    r"|(?P<arxiv>arXiv:(?P<ax>\d{4}\.\d{4,5}(?:v\d+)?))"
    r"|(?P<url>https?://[^\s)]+[^\s).,;])"
    r"|(?P<note>\[AUTHORS?:\s*(?P<nt>[^\]]*)\])"
)

UNI_TEX = {"\u2013": "--", "\u2014": "---", "\u2212": "$-$", "\u2264": "$\\leq$", "\u2265": "$\\geq$",
           "\u2248": "$\\approx$", "\u00b1": "$\\pm$", "\u00d7": "$\\times$", "\u2026": "\\ldots{}",
           "\u2192": "$\\rightarrow$", "\u201c": "``", "\u201d": "''", "\u2018": "`", "\u2019": "'",
           "\u00a0": "~", "\u03c1": "$\\rho$", "\u03c4": "$\\tau$", "\u03c7": "$\\chi$", "\u03b1": "$\\alpha$",
           "\u2009": "\\,", "\u00e9": "\\'e", "\u0161": "\\v{s}", "\u00e8": "\\`e", "\u00f6": "\\\"o",
           "\u00fc": "\\\"u", "\u00e4": "\\\"a", "\u0107": "\\'c", "\u011b": "\\v{e}", "\u017d": "\\v{Z}",
           "\u017e": "\\v{z}"}


def tex_escape(s: str) -> str:
    s = s.replace("\\", "\\textbackslash{}")
    for a, b in [("&", "\\&"), ("%", "\\%"), ("$", "\\$"), ("#", "\\#"), ("_", "\\_"), ("{", "\\{"),
                 ("}", "\\}"), ("~", "\\textasciitilde{}"), ("^", "\\textasciicircum{}")]:
        s = s.replace(a, b)
    return "".join(UNI_TEX.get(ch, ch) for ch in s)


def to_tex(text: str, doc: dict) -> str:
    out, pos = [], 0
    for m in INLINE.finditer(text):
        out.append(tex_escape(text[pos:m.start()]))
        if m.group("cite"):
            keys = re.findall(r"@([\w-]+)", m.group("keys"))
            out.append("\\cite{" + ",".join(keys) + "}")
        elif m.group("xref"):
            kind = m.group("xk").split(":")[0]
            out.append({"fig": "Fig.~", "tab": "Table~", "eq": ""}[kind] + "\\ref{" + m.group("xk") + "}")
        elif m.group("math"):
            out.append("$" + m.group("mt") + "$")
        elif m.group("bold"):
            out.append("\\textbf{" + to_tex(m.group("bt"), doc) + "}")
        elif m.group("ital"):
            out.append("\\emph{" + to_tex(m.group("it"), doc) + "}")
        elif m.group("code"):
            out.append("\\texttt{" + tex_escape(m.group("ct")) + "}")
        elif m.group("doi"):
            # IEEE prints "doi: 10.xxxx/yyy"; the DOI itself links to https://doi.org/...
            dv = m.group("dv")
            out.append("doi: \\href{https://doi.org/" + dv + "}{\\nolinkurl{" + dv + "}}")
        elif m.group("arxiv"):
            ax = m.group("ax")
            out.append("\\href{https://arxiv.org/abs/" + ax + "}{arXiv:" + ax + "}")
        elif m.group("url"):
            # Keep "https://" on one line, so a copied link is not split inside the scheme.
            u = m.group("url")
            scheme, rest = re.match(r"(https?://)(.*)", u).groups()
            out.append("\\protect\\href{" + u + "}{\\mbox{" + scheme + "}\\protect\\nolinkurl{" + rest + "}}")
        elif m.group("note"):
            out.append("\\authnote{" + to_tex(m.group("nt"), doc) + "}")
        pos = m.end()
    out.append(tex_escape(text[pos:]))
    return "".join(out)


# ---- inline LaTeX math to Word runs (italic variables, sub/superscripts, Greek letters)
GREEK = {"rho": "\u03c1", "tau": "\u03c4", "chi": "\u03c7", "alpha": "\u03b1", "beta": "\u03b2",
         "sigma": "\u03c3", "mu": "\u03bc", "Delta": "\u0394", "lambda": "\u03bb", "Phi": "\u03a6",
         "Sigma": "\u03a3", "pi": "\u03c0", "kappa": "\u03ba", "epsilon": "\u03b5", "phi": "\u03c6"}
SYMB = {"leq": "\u2264", "geq": "\u2265", "le": "\u2264", "ge": "\u2265", "times": "\u00d7", "approx": "\u2248",
        "pm": "\u00b1", "cdot": "\u00b7", "ldots": "\u2026", "to": "\u2192", "rightarrow": "\u2192",
        "neq": "\u2260", "in": "\u2208", "infty": "\u221e", "mid": "|", "sim": "\u223c", ",": "\u2009",
        "quad": "\u2003", ";": "\u2005", "%": "%", "{": "{", "}": "}", "ln": "ln", "log": "log", "sin": "sin",
        "max": "max", "min": "min", "exp": "exp", "lfloor": "\u230a", "rfloor": "\u230b", "lvert": "|",
        "rvert": "|", "left": "", "right": "", "big": "", "Big": "", "!": "", "nolimits": ""}


def math_runs(tex: str, base: dict | None = None) -> list[dict]:
    base = dict(base or {})
    runs: list[dict] = []
    i = 0

    def group(j):
        if j < len(tex) and tex[j] == "{":
            depth, k = 0, j
            while k < len(tex):
                depth += {"{": 1, "}": -1}.get(tex[k], 0)
                if depth == 0:
                    return tex[j + 1:k], k + 1
                k += 1
        if j < len(tex) and tex[j] == "\\":
            m = re.match(r"\\[A-Za-z]+", tex[j:])
            return m.group(0), j + len(m.group(0))
        return tex[j:j + 1], j + 1

    while i < len(tex):
        c = tex[i]
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+|.)", tex[i:])
            name = m.group(1)
            i += len(m.group(0))
            if name in ("hat", "tilde", "bar"):
                g, i = group(i)
                mark = {"hat": "\u0302", "tilde": "\u0303", "bar": "\u0304"}[name]
                sub_runs = math_runs(g, base)
                if sub_runs:
                    sub_runs[0] = {**sub_runs[0], "t": sub_runs[0]["t"][:1] + mark + sub_runs[0]["t"][1:]}
                runs += sub_runs
                continue
            if name == "mathcal":
                g, i = group(i)
                runs.append({"t": g, **base, "i": 0})
                continue
            if name in ("mathrm", "text", "textrm", "operatorname", "mathit", "mathbf"):
                g, i = group(i)
                style = {"i": 0} if name != "mathit" else {"i": 1}
                if name == "mathbf":
                    style = {"b": 1, "i": 0}
                runs += [{**r, **style} for r in math_runs(g, base)] if name == "mathit" else \
                    [{"t": g.replace("\\,", "\u2009").replace("~", " "), **base, **style}]
            elif name == "frac":
                a, i = group(i)
                b2, i = group(i)
                runs += math_runs(a, base) + [{"t": "/", **base, "i": 0}] + math_runs(b2, base)
            elif name == "sqrt":
                a, i = group(i)
                runs += [{"t": "\u221a(", **base, "i": 0}] + math_runs(a, base) + [{"t": ")", **base, "i": 0}]
            elif name in GREEK:
                runs.append({"t": GREEK[name], **base, "i": 1})
            elif name in SYMB:
                if SYMB[name]:
                    runs.append({"t": SYMB[name], **base, "i": 0})
            else:
                runs.append({"t": name, **base, "i": 0})
        elif c in "_^":
            g, i = group(i + 1)
            key = "sub" if c == "_" else "sup"
            runs += [{**r, key: 1} for r in math_runs(g, base)]
        elif c in "{}":
            i += 1
        elif c == "~":
            runs.append({"t": "\u00a0", **base, "i": 0})
            i += 1
        elif c.isalpha():
            runs.append({"t": c, **base, "i": 1})
            i += 1
        elif c == "-":
            runs.append({"t": "\u2212", **base, "i": 0})
            i += 1
        else:
            t = {"=": " = ", "<": " < ", ">": " > ", "+": " + "}.get(c, c) if c in "=<>+" else c
            runs.append({"t": t, **base, "i": 0})
            i += 1
    # merge adjacent runs with identical style
    merged: list[dict] = []
    for r in runs:
        if merged and {k: v for k, v in merged[-1].items() if k != "t"} == {k: v for k, v in r.items() if k != "t"}:
            merged[-1]["t"] += r["t"]
        else:
            merged.append(dict(r))
    return merged


def to_runs(text: str, doc: dict, style: dict | None = None) -> list[dict]:
    style = dict(style or {})
    out, pos = [], 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            out.append({"t": text[pos:m.start()], **style})
        if m.group("cite"):
            keys = re.findall(r"@([\w-]+)", m.group("keys"))
            nums = sorted(doc["cite_num"][k] for k in keys)
            out.append({"t": format_cites(nums), **style})
        elif m.group("xref"):
            kind = m.group("xk").split(":")[0]
            out.append({"t": {"fig": "Fig. ", "tab": "Table ", "eq": ""}[kind] + doc["xref"][m.group("xk")], **style})
        elif m.group("math"):
            out += math_runs(m.group("mt"), style)
        elif m.group("bold"):
            out += to_runs(m.group("bt"), doc, {**style, "b": 1})
        elif m.group("ital"):
            out += to_runs(m.group("it"), doc, {**style, "i": 1})
        elif m.group("code"):
            out.append({"t": m.group("ct"), **style, "mono": 1})
        elif m.group("doi"):
            dv = m.group("dv")
            out.append({"t": "doi: ", **style})
            out.append({"t": dv, **style, "link": "https://doi.org/" + dv})
        elif m.group("arxiv"):
            ax = m.group("ax")
            out.append({"t": "arXiv:" + ax, **style, "link": "https://arxiv.org/abs/" + ax})
        elif m.group("url"):
            out.append({"t": m.group("url"), **style, "link": m.group("url")})
        elif m.group("note"):
            out.append({"t": "[AUTHOR: ", **style, "b": 1, "red": 1})
            out += [{**r, "b": 1, "red": 1} for r in to_runs(m.group("nt"), doc, style)]
            out.append({"t": "]", **style, "b": 1, "red": 1})
        pos = m.end()
    if pos < len(text):
        out.append({"t": text[pos:], **style})
    return out


def format_cites(nums: list[int]) -> str:
    """IEEE style: [1], [3]-[5]."""
    parts, k = [], 0
    while k < len(nums):
        j = k
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        parts.append(f"[{nums[k]}]" if j - k < 2 else f"[{nums[k]}]\u2013[{nums[j]}]")
        if j - k == 1:
            parts.append(f"[{nums[j]}]")
        k = j + 1
    return ", ".join(parts)


# ------------------------------------------------------------------------------------ LaTeX
PREAMBLE = r"""\documentclass[journal]{IEEEtran}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{cite}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{array}
\usepackage{booktabs}
\usepackage{tabularx}
\usepackage{xcolor}
\usepackage[hyphens]{url}
\makeatletter\def\UrlBigBreaks{\do@url@hyp}\makeatother  % break after '-' but not after ':'
\def\UrlOrds{\do\*\do\-\do\~\do\:}
\definecolor{linkblue}{rgb}{0.05,0.20,0.55}
\usepackage[colorlinks=true,linkcolor=black,citecolor=black,urlcolor=linkblue]{hyperref}
\urlstyle{same}
\newcommand{\authnote}[1]{\textcolor{red}{\textbf{[AUTHOR: #1]}}}
\newcolumntype{P}[1]{>{\raggedright\arraybackslash}p{#1}}
\hyphenation{Java-Script Word-Press Code-Igniter web-pack Seq-uel-ize Lar-a-vel}
"""


def tex_table(b: dict, doc: dict) -> str:
    page = b["width"] == "page"
    env = "table*" if page else "table"
    ncol = len(b["header"])
    out = [f"\\begin{{{env}}}[!t]", "\\centering", f"\\caption{{{to_tex(b['caption'], doc)}}}",
           f"\\label{{{b['id']}}}", f"\\{b['size']}", f"\\setlength{{\\tabcolsep}}{{{b['sep']}}}"]
    if b.get("stretch"):
        out.append(f"\\renewcommand{{\\arraystretch}}{{{b['stretch']}}}")
    cols = b["cols"]
    if page:
        out.append("\\begin{tabular*}{\\textwidth}{@{\\extracolsep{\\fill}}" + cols + "@{}}")
    else:
        out.append("\\begin{tabular}{@{}" + cols + "@{}}")
    out += ["\\toprule", " & ".join(to_tex(c, doc) for c in b["header"]) + " \\\\", "\\midrule"]
    for r in b["rows"]:
        if r[0].startswith("_") and r[0].endswith("_") and not any(r[1:]):
            out.append(f"\\multicolumn{{{ncol}}}{{@{{}}l}}{{\\emph{{{to_tex(r[0].strip('_'), doc)}}}}} \\\\")
        else:
            out.append(" & ".join(to_tex(c, doc) for c in r) + " \\\\")
    out.append("\\bottomrule")
    out.append("\\end{tabular*}" if page else "\\end{tabular}")
    if b["note"]:
        out.append("\\par\\vspace{3pt}\\parbox{" + ("\\textwidth" if page else "\\columnwidth")
                   + "}{\\raggedright\\scriptsize " + to_tex(b["note"], doc) + "}")
    out.append(f"\\end{{{env}}}")
    return "\n".join(out)


def write_latex(doc: dict) -> str:
    m = doc["meta"]
    T = [PREAMBLE]
    pdf_title = re.sub(r"[{}\\$%#&_^~]", "", m["title"])
    pdf_authors = "; ".join(re.sub(r"[{}\\$%#&_^~]", "", a) for a in m["authors"].split(", "))
    T.append("\\hypersetup{pdftitle={" + pdf_title + "},pdfauthor={" + pdf_authors + "}}\n\\begin{document}\n")
    T.append(f"\\title{{{to_tex(m['title'], doc)}}}\n")
    authors = m["authors"].split(", ")
    names = ", ".join(authors[:-1]) + ", and " + authors[-1] if len(authors) > 2 else " and ".join(authors)
    T.append("\\author{" + tex_escape(names) + "%\n\\thanks{" + to_tex(m["affiliation"], doc) + "}%\n"
             + ("\\thanks{" + to_tex(m["thanks"], doc) + "}" if m.get("thanks") else "") + "}\n")
    T.append("\\markboth{" + to_tex(m.get("running", ""), doc) + "}{" + to_tex(m.get("running", ""), doc) + "}\n")
    T.append("\\maketitle\n")
    T.append("\\begin{abstract}\n" + to_tex(doc["abstract"], doc) + "\n\\end{abstract}\n")
    T.append("\\begin{IEEEkeywords}\n" + to_tex(doc["keywords"], doc) + "\n\\end{IEEEkeywords}\n")
    first = True
    for b in doc["blocks"]:
        t = b["type"]
        if t == "section":
            T.append(("\n\\section{" if b["numbered"] else "\n\\section*{") + to_tex(b["title"], doc) + "}\n")
        elif t == "subsection":
            T.append("\n\\subsection{" + to_tex(b["title"], doc) + "}\n")
        elif t == "para":
            tex = to_tex(b["text"], doc)
            if first:
                tex = re.sub(r"^(\w)(\w*)", r"\\IEEEPARstart{\1}{\2}", tex, count=1)
                first = False
            T.append(tex + "\n\n")
        elif t in ("bullets", "numbered"):
            env = "itemize" if t == "bullets" else "enumerate"
            T.append(f"\\begin{{{env}}}\n" + "".join("\\item " + to_tex(x, doc) + "\n" for x in b["items"])
                     + f"\\end{{{env}}}\n")
        elif t == "equation":
            T.append("\\begin{equation}\n" + b["latex"] + "\n\\label{" + b["id"] + "}\n\\end{equation}\n")
        elif t == "figure":
            env = "figure*" if b["width"] == "page" else "figure"
            w = ("\\textwidth" if b["width"] == "page" else "\\columnwidth")
            if b["scale"] != 1.0:
                w = f"{b['scale']}{w}"
            T.append(f"\\begin{{{env}}}[!t]\n\\centering\n\\includegraphics[width={w}]{{figures/{b['file']}.pdf}}\n"
                     f"\\caption{{{to_tex(b['caption'], doc)}}}\n\\label{{{b['id']}}}\n\\end{{{env}}}\n")
        elif t == "table":
            T.append(tex_table(b, doc) + "\n")
    T.append("\n\\begin{thebibliography}{99}\n")
    for k in doc["cite_order"]:
        T.append(f"\\bibitem{{{k}}} {to_tex(doc['refs'][k], doc)}\n")
    T.append("\\end{thebibliography}\n\n\\end{document}\n")
    return "".join(T)


# ------------------------------------------------------------------------------------ Word
def blocks_for_word(doc: dict) -> dict:
    m = doc["meta"]
    out = {"title": m["title"], "authors": m["authors"], "affiliation": to_runs(m["affiliation"], doc),
           "thanks": to_runs(m.get("thanks", ""), doc), "abstract": to_runs(doc["abstract"], doc),
           "keywords": to_runs(doc["keywords"], doc), "blocks": [], "refs": []}
    for b in doc["blocks"]:
        t = b["type"]
        if t == "section":
            out["blocks"].append({"type": t, "num": b.get("num"), "title": b["title"]})
        elif t == "subsection":
            out["blocks"].append({"type": t, "num": b["num"], "title": b["title"]})
        elif t == "para":
            out["blocks"].append({"type": t, "runs": to_runs(b["text"], doc)})
        elif t in ("bullets", "numbered"):
            out["blocks"].append({"type": t, "items": [to_runs(x, doc) for x in b["items"]]})
        elif t == "equation":
            out["blocks"].append({"type": t, "num": b["num"], "latex": b["latex"]})
        elif t == "figure":
            out["blocks"].append({"type": t, "num": b["num"], "file": str(FIG_SRC / f"{b['file']}.png"),
                                  "width": b["width"], "scale": b["scale"], "caption": to_runs(b["caption"], doc)})
        elif t == "table":
            out["blocks"].append({
                "type": t, "num": b["num"], "width": b["width"], "widths": b["widths"], "cols": b["cols"],
                "align": b.get("align"),
                "caption": to_runs(b["caption"], doc), "header": [to_runs(c, doc) for c in b["header"]],
                "rows": [{"group": to_runs(r[0].strip("_"), doc)} if (r[0].startswith("_") and r[0].endswith("_")
                                                                         and not any(r[1:]))
                         else {"cells": [to_runs(c, doc) for c in r]} for r in b["rows"]],
                "note": to_runs(b["note"], doc) if b["note"] else None})
    for k in doc["cite_order"]:
        out["refs"].append({"num": doc["cite_num"][k], "runs": to_runs(doc["refs"][k], doc)})
    return out


OMML_ORDER = {"m:dPr": ["m:begChr", "m:sepChr", "m:endChr", "m:grow", "m:shp", "m:ctrlPr"],
              "m:mcPr": ["m:count", "m:mcJc"],
              "m:rPr": ["m:lit", "m:nor", "m:scr", "m:sty", "m:brk", "m:aln"]}


def fix_omml_order(xml: str) -> str:
    """pandoc writes some math property elements in an order the OOXML schema rejects
    (e.g. endChr before sepChr); Word may refuse such files, so restore the schema order."""
    for tag, order in OMML_ORDER.items():
        def fix(m, tag=tag, order=order):
            inner = m.group(1)
            kids = re.findall(r"<m:\w+(?:\s[^>]*)?/>", inner)
            if "".join(kids).replace(" ", "") != inner.replace(" ", ""):
                return m.group(0)
            name = lambda k: re.match(r"<(m:\w+)", k).group(1)  # noqa: E731
            kids.sort(key=lambda k: order.index(name(k)) if name(k) in order else len(order))
            return f"<{tag}>" + "".join(kids) + f"</{tag}>"
        xml = re.sub(rf"<{tag}>(.*?)</{tag}>", fix, xml, flags=re.S)
    return xml


def omml_equations(latex_list: list[str]) -> list[str]:
    """Convert display equations to Office Math XML with pandoc."""
    BUILD.mkdir(parents=True, exist_ok=True)
    md = "\n\n".join(f"$${x}$$" for x in latex_list) + "\n"
    (BUILD / "equations.md").write_text(md)
    subprocess.run(["pandoc", str(BUILD / "equations.md"), "-o", str(BUILD / "equations.docx")], check=True)
    xml = zipfile.ZipFile(BUILD / "equations.docx").read("word/document.xml").decode()
    found = [fix_omml_order(x) for x in re.findall(r"<m:oMath>.*?</m:oMath>", xml, re.S)]
    if len(found) != len(latex_list):
        raise SystemExit(f"pandoc returned {len(found)} equations for {len(latex_list)}")
    return found


def inject_equations(docx: Path, omml: list[str]) -> None:
    tmp = docx.with_suffix(".tmp.docx")
    with zipfile.ZipFile(docx) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                xml = data.decode()
                for k, eq in enumerate(omml, 1):
                    pat = re.compile(r"<w:r>(?:(?!</w:r>).)*?EQPLACEHOLDER" + str(k) + r"\b(?:(?!</w:r>).)*?</w:r>", re.S)
                    xml, n = pat.subn(lambda _m: eq, xml, count=1)
                    if n != 1:
                        raise SystemExit(f"placeholder for equation {k} not found")
                data = xml.encode()
            if not item.filename.endswith("/"):
                zout.writestr(item, data)
    tmp.replace(docx)


# ------------------------------------------------------------------------------------ main
def main(argv: list[str] | None = None) -> None:
    argv = argv if argv is not None else sys.argv[1:]
    values = compute_values()
    md = (HERE / "manuscript.md").read_text()
    missing = sorted(set(re.findall(r"\{\{(\w+)\}\}", md)) - set(values))
    if missing:
        raise SystemExit(f"values missing for placeholders: {missing}")
    md = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], md)
    doc = number(parse(md))

    # LaTeX
    (LATEX / "figures").mkdir(parents=True, exist_ok=True)
    for b in doc["blocks"]:
        if b["type"] == "figure":
            shutil.copy(FIG_SRC / f"{b['file']}.pdf", LATEX / "figures" / f"{b['file']}.pdf")
    (LATEX / "main.tex").write_text(write_latex(doc))
    print("wrote", LATEX / "main.tex")

    # Word
    BUILD.mkdir(parents=True, exist_ok=True)
    WORD.mkdir(parents=True, exist_ok=True)
    wb = blocks_for_word(doc)
    (BUILD / "blocks.json").write_text(json.dumps(wb, indent=1, ensure_ascii=False))
    out = WORD / "manuscript.docx"
    subprocess.run(["node", str(HERE / "build_docx.js"), str(BUILD / "blocks.json"), str(out)], check=True)
    eqs = [b.get("word_latex", b["latex"]) for b in doc["blocks"] if b["type"] == "equation"]
    if eqs:
        inject_equations(out, omml_equations(eqs))
    print("wrote", out)

    if "--pdf" in argv:
        for _ in range(2):
            subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"], cwd=LATEX,
                           check=True, stdout=subprocess.DEVNULL)
        print("wrote", LATEX / "main.pdf")


if __name__ == "__main__":
    main()
