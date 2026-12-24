"""The paper in the Word template of the International Journal of Emerging Engineering and
Technology (IJEET), the journal it is submitted to.

    python paper/ijeet/build_ijeet.py          # Word file
    python paper/ijeet/build_ijeet.py --pdf    # Word file and a PDF (needs LibreOffice)

Reads the paper as paper/build.py does (paper/manuscript.md, numbers from results/summary.json via
paper/values.py) and writes it into the journal's own template (template/): its page size, margins,
columns, header, first-page footer, styles and numbering. Text, numbers, tables, equations and
references are taken over unchanged; the only edits are the ones IJEET asks for (keywords, title
block, end statements, AI Use Statement). Figures are rendered from results/figures/*.pdf at 400 dpi
and also exported as separate files (figures/chaud1.pdf ...), as the journal asks.
Needs pandoc and Pillow (as paper/build.py), poppler's pdftoppm, and LibreOffice for --pdf
(set SOFFICE to another command if soffice is not on the PATH).
"""
from __future__ import annotations

import datetime as dt
import io
import os
import re
import shlex
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PIL import Image

WORK = Path(__file__).resolve().parent          # paper/ijeet
REPO = WORK.parents[1]
sys.path.insert(0, str(REPO / "paper"))
import build as B  # noqa: E402  (paper/build.py: parser, numbering, inline runs, equations)

B.BUILD = REPO / "paper" / "build" / "ijeet"   # scratch files (git-ignored)
TEMPLATE = WORK / "template" / "IJEET_Template_2026.docx"
FIGDIR = B.BUILD / "figures_png"               # figures rendered from results/figures/*.pdf
OUT = WORK / "Chaudhary_Javed_IJEET_Manuscript.docx"
DPI = 400                                      # at printed size; IJEET asks for at least 300

COL_W, FULL_W, GAP = 5040, 10368, 288          # template: two 3.5 in columns, 0.2 in gap
PAGE = ('<w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1008" w:right="936" w:bottom="1008" w:left="936" w:header="432" '
        'w:footer="432" w:gutter="0"/>')
FONT = "Times New Roman"
RED = "C00000"

# ------------------------------------------------------------------ changes IJEET asks for
# 4-6 keywords in alphabetical order (submission guidelines + template); taken from the 9 we had.
KEYWORDS = ("Cyclomatic complexity, machine learning, maintainability index, replication, "
            "software metrics, synthetic data")
AUTHORS_LINE = "Hamza Tahir Chaudhary and Abqa Javed"
DEPT = "Department of Computer Science, University of Engineering and Technology, Lahore, Pakistan"
AFFIL_LINES = [f"Hamza Tahir Chaudhary, {DEPT} (Email: hamzach3163@gmail.com)",
               f"Abqa Javed, {DEPT} (Email: abqa.javed@uet.edu.pk)"]
CORR_LINE = "Corresponding author: Hamza Tahir Chaudhary (Email: hamzach3163@gmail.com)"
RECEIVED = "Received: 12/01/202X, Revised: 22/03/202X, Accepted: 15/06/202X"   # filled by the journal
HEADER_OLD = "Volume: 2, Number: 1, Pages: 1- 8, Year: 2023"                    # template's example issue
HEADER_NEW = "Volume: XX, Number: XX, Pages: XX\u2013XX, Year: 20XX"
FUNDING = "This research received no external funding."
AI_TOOL_OLD, AI_TOOL_NEW = "Claude (Anthropic)", "Claude (Anthropic, Claude Opus 5.5 model)"
CONTRIB = ("H.T.C. designed the study, collected the data, wrote the code, carried out the analysis and wrote "
           "the manuscript, with help from the AI tool described in the AI Use Statement. A.J. supervised the work, "
           "gave guidance throughout, monitored its progress and reviewed the manuscript.")


# ------------------------------------------------------------------ XML helpers
def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def rpr(size=20, b=0, i=0, sc=0, sup=0, sub=0, color=None, font=FONT, rstyle=None, pos=None) -> str:
    x = []
    if rstyle:
        x.append(f'<w:rStyle w:val="{rstyle}"/>')
    x.append(f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/>')
    if b:
        x.append("<w:b/><w:bCs/>")
    if i:
        x.append("<w:i/><w:iCs/>")
    if sc:
        x.append("<w:smallCaps/>")
    if color:
        x.append(f'<w:color w:val="{color}"/>')
    if pos is not None:
        x.append(f'<w:position w:val="{pos}"/>')
    x.append(f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>')
    if sup:
        x.append('<w:vertAlign w:val="superscript"/>')
    elif sub:
        x.append('<w:vertAlign w:val="subscript"/>')
    return "<w:rPr>" + "".join(x) + "</w:rPr>"


def run(t: str, **kw) -> str:
    return f'<w:r>{rpr(**kw)}<w:t xml:space="preserve">{esc(t)}</w:t></w:r>'


def ppr(style=None, keep_next=0, keep_lines=0, frame=None, widow=None, num=None, tabs=None,
        before=None, after=None, line=None, rule="auto", ind=None, jc=None, talign=None,
        mark=None, sect=None) -> str:
    x = []
    if style:
        x.append(f'<w:pStyle w:val="{style}"/>')
    if keep_next:
        x.append("<w:keepNext/>")
    if keep_lines:
        x.append("<w:keepLines/>")
    if frame:
        x.append(frame)
    if widow is not None:
        x.append(f'<w:widowControl w:val="{1 if widow else 0}"/>')
    if num:
        x.append(f'<w:numPr><w:ilvl w:val="{num[1]}"/><w:numId w:val="{num[0]}"/></w:numPr>')
    if tabs:
        x.append("<w:tabs>" + "".join(f'<w:tab w:val="{v}" w:pos="{p}"/>' for v, p in tabs) + "</w:tabs>")
    sp = []
    if before is not None:
        sp.append(f'w:before="{before}"')
    if after is not None:
        sp.append(f'w:after="{after}"')
    if line is not None:
        sp.append(f'w:line="{line}" w:lineRule="{rule}"')
    if sp:
        x.append("<w:spacing " + " ".join(sp) + "/>")
    if ind:
        x.append("<w:ind " + " ".join(f'w:{k}="{v}"' for k, v in ind.items()) + "/>")
    if jc:
        x.append(f'<w:jc w:val="{jc}"/>')
    if talign:
        x.append(f'<w:textAlignment w:val="{talign}"/>')
    x.append(mark if mark else rpr(20))
    if sect:
        x.append(sect)
    return "<w:pPr>" + "".join(x) + "</w:pPr>"


def para(content: str, **kw) -> str:
    return f"<w:p>{ppr(**kw)}{content}</w:p>"


class Rels:
    """New relationships of word/document.xml (hyperlinks and images)."""
    HL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
    IMG = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"

    def __init__(self):
        self.items: list[tuple[str, str, str, bool]] = []
        self.links: dict[str, str] = {}

    def add(self, kind: str, target: str, external: bool = False) -> str:
        if kind == self.HL and target in self.links:
            return self.links[target]
        rid = f"rId{1001 + len(self.items)}"
        self.items.append((rid, kind, target, external))
        if kind == self.HL:
            self.links[target] = rid
        return rid

    def xml(self) -> str:
        out = []
        for rid, kind, target, ext in self.items:
            mode = ' TargetMode="External"' if ext else ""
            out.append(f'<Relationship Id="{rid}" Type="{kind}" Target="{esc(target)}"{mode}/>')
        return "".join(out)


rels = Rels()
ET_AL = re.compile(r"\bet al\.")


def tidy(rs: list[dict]) -> list[dict]:
    """Collapse the double spaces that appear where a math run (" < ") meets text, and the
    space after an opening bracket ("( > 20)" -> "(> 20)"). Only spacing changes."""
    out: list[dict] = []
    prev = ""
    for r in rs:
        t = re.sub(r" {2,}", " ", r["t"])
        if out and t.startswith(" ") and (prev.endswith(" ") or prev.endswith("(") or prev.endswith("[")):
            t = t.lstrip(" ")
        if not t:
            continue
        out.append({**r, "t": t})
        prev = t
    return out


def runs_xml(rs: list[dict], size: int, base: dict | None = None) -> str:
    """Runs from paper/build.py's run dicts (t, b, i, sub, sup, mono, link, red)."""
    base = base or {}
    out = []
    for r in tidy(rs):
        kw = dict(size=size, b=r.get("b") or base.get("b"), i=r.get("i") or base.get("i"),
                  sc=base.get("sc"), sup=r.get("sup"), sub=r.get("sub"))
        if r.get("mono"):
            kw.update(font="Courier New", size=size - 2)
        if r.get("red"):
            kw.update(color=RED)
        if r.get("link"):
            rid = rels.add(Rels.HL, r["link"], True)
            out.append(f'<w:hyperlink r:id="{rid}" w:history="1">{run(r["t"], rstyle="Hyperlink", **kw)}</w:hyperlink>')
            continue
        # the template asks for "et al." in italics
        pos, t = 0, r["t"]
        for m in ET_AL.finditer(t):
            if m.start() > pos:
                out.append(run(t[pos:m.start()], **kw))
            out.append(run(m.group(0), **{**kw, "i": 1}))
            pos = m.end()
        if pos < len(t):
            out.append(run(t[pos:], **kw))
    return "".join(out)


def text_runs(text: str, doc: dict) -> list[dict]:
    return B.to_runs(text, doc)


def tiny_break(cols: int, first_page: bool = False) -> str:
    """An almost invisible paragraph that ends a section (continuous section break)."""
    sect = ("<w:sectPr><w:type w:val=\"continuous\"/>" + PAGE
            + (f'<w:cols w:num="2" w:space="{GAP}"/>' if cols == 2 else f'<w:cols w:space="{GAP}"/>')
            + ("<w:titlePg/>" if first_page else "") + "</w:sectPr>")
    return para("", before=0, after=0, line=20, rule="exact", mark=rpr(2), sect=sect)


# ------------------------------------------------------------------ blocks
def body_para(rs: list[dict], first_indent: int = 202) -> str:
    return para(runs_xml(rs, 20), widow=0, before=0, after=0, line=252,
                ind={"left": 0, "right": 0, "firstLine": first_indent}, jc="both")


def drop_cap(rs: list[dict]) -> list[str]:
    """IEEE opening: a two-line drop cap and the rest of the first word in small capitals."""
    first = rs[0]
    m = re.match(r"(\w)(\w*)(.*)", first["t"], re.S)
    letter, word, rest = m.groups()
    frame = ('<w:framePr w:dropCap="drop" w:lines="2" w:hSpace="0" w:wrap="around" '
             'w:vAnchor="text" w:hAnchor="text"/>')
    cap = para(run(letter, size=56, pos=-4), keep_next=1, frame=frame, before=0, after=0, line=504,
               rule="exact", jc="both", talign="baseline", mark=rpr(56, pos=-4))
    tail = [{**first, "t": rest}] + rs[1:]
    text = run(word.upper(), size=20, sc=1) + runs_xml(tail, 20)
    return [cap, para(text, widow=0, before=0, after=0, line=252,
                      ind={"left": 0, "right": 0, "firstLine": 0}, jc="both")]


def heading1(title: str) -> str:
    return para(run(title, size=20, sc=1), style="Heading1", keep_next=1, num=(1, 0), before=240,
                after=80, jc="center", mark=rpr(20, sc=1))


def heading2(title: str) -> str:
    return para(run(title, size=20, i=1), style="Heading2", keep_next=1, num=(1, 1), before=120,
                after=60, mark=rpr(20, i=1))


def bullets(items: list[list[dict]]) -> list[str]:
    return [para(runs_xml(it, 20), widow=0, num=(50, 0), before=0, after=20, line=252,
                 ind={"left": 300, "hanging": 200}, jc="both") for it in items]


def equation(omml: str, num: str) -> str:
    content = f"<w:r>{rpr(20)}<w:tab/></w:r>{omml}<w:r>{rpr(20)}<w:tab/><w:t>({num})</w:t></w:r>"
    return para(content, style="Equation", keep_lines=1, widow=0, tabs=[("center", COL_W // 2), ("right", COL_W)],
                before=100, after=100, line=252, jc="left")


_docpr = [1000]


def image_run(png: Path, width_in: float, descr: str) -> str:
    _docpr[0] += 1
    n = _docpr[0]
    w, h = Image.open(png).size
    cx = round(width_in * 914400)
    cy = round(cx * h / w)
    rid = rels.add(Rels.IMG, f"media/{png.name}")
    MEDIA[png.name] = png
    return (f'<w:r>{rpr(20)}<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
            f'<wp:docPr id="{n}" name="Figure {n}" descr="{esc(descr)}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="{png.name}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData>'
            "</a:graphic></wp:inline></w:drawing></w:r>")


MEDIA: dict[str, Path] = {}


def figure(b: dict) -> list[str]:
    name = Path(b["file"]).stem
    width_in = (FULL_W if b["width"] == "page" else COL_W) / 1440 * (b.get("scale") or 1.0)
    caption_text = "".join(r["t"] for r in b["caption"])
    img = para(image_run(FIGDIR / f"{name}.png", width_in, f"Fig. {b['num']}. {caption_text}"),
               keep_next=1, before=120, after=60, line=240, jc="center")
    cap = para(run(f"Fig. {b['num']}.  ", size=16) + runs_xml(b["caption"], 16), style="FigureCaption",
               keep_lines=1, before=0, after=160, line=240, jc="both", mark=rpr(16))
    return [img, cap]


def cell(rs, w, al, top=0, bottom=0, span=None, keep=False, italic=False) -> str:
    bd = [f'<w:top w:val="single" w:sz="{top}" w:space="0" w:color="000000"/>' if top else '<w:top w:val="nil"/>',
          '<w:left w:val="nil"/>',
          f'<w:bottom w:val="single" w:sz="{bottom}" w:space="0" w:color="000000"/>' if bottom else '<w:bottom w:val="nil"/>',
          '<w:right w:val="nil"/>']
    tcpr = (f'<w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>' + (f'<w:gridSpan w:val="{span}"/>' if span else "")
            + "<w:tcBorders>" + "".join(bd) + '</w:tcBorders><w:vAlign w:val="center"/></w:tcPr>')
    jc = {"l": "left", "r": "right", "c": "center"}[al]
    p = para(runs_xml(rs, 16, {"i": italic}), keep_next=keep, keep_lines=1, before=0, after=0, line=240,
             jc=jc, mark=rpr(16))
    return f"<w:tc>{tcpr}{p}</w:tc>"


def table(b: dict) -> list[str]:
    W = FULL_W if b["width"] == "page" else COL_W
    total = sum(b["widths"])
    widths = [int(W * x / total) for x in b["widths"]]
    widths[-1] += W - sum(widths)
    align = list(b.get("align") or re.sub(r"[^lcr]", "", b["cols"]))
    assert len(align) == len(widths) == len(b["header"]), b["num"]
    out = [para(run(f"TABLE {b['num']}", size=16, sc=1), style="TableTitle", keep_next=1, before=160,
                after=0, line=240, jc="center", mark=rpr(16, sc=1)),
           para(runs_xml(b["caption"], 16, {"sc": 1}), style="TableTitle", keep_next=1, before=0, after=80,
                line=240, jc="center", mark=rpr(16, sc=1))]
    rows = ['<w:tr><w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>'
            + "".join(cell(c, widths[j], align[j], top=8, bottom=4, keep=True) for j, c in enumerate(b["header"]))
            + "</w:tr>"]
    last = len(b["rows"]) - 1
    for k, r in enumerate(b["rows"]):
        bottom = 8 if k == last else 0
        keep = k != last or bool(b["note"])
        if "group" in r:
            cells = cell(r["group"], W, "l", bottom=bottom, span=len(widths), keep=keep, italic=True)
        else:
            cells = "".join(cell(c, widths[j], align[j], bottom=bottom, keep=keep) for j, c in enumerate(r["cells"]))
        rows.append(f"<w:tr><w:trPr><w:cantSplit/></w:trPr>{cells}</w:tr>")
    tblpr = (f'<w:tblPr><w:tblW w:w="{W}" w:type="dxa"/><w:jc w:val="center"/>'
             '<w:tblBorders><w:top w:val="nil"/><w:left w:val="nil"/><w:bottom w:val="nil"/><w:right w:val="nil"/>'
             '<w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders><w:tblLayout w:type="fixed"/>'
             '<w:tblCellMar><w:top w:w="20" w:type="dxa"/><w:left w:w="50" w:type="dxa"/>'
             '<w:bottom w:w="20" w:type="dxa"/><w:right w:w="50" w:type="dxa"/></w:tblCellMar></w:tblPr>')
    grid = "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + "</w:tblGrid>"
    out.append(f"<w:tbl>{tblpr}{grid}{''.join(rows)}</w:tbl>")
    if b["note"]:
        out.append(para(runs_xml(b["note"], 16), before=40, after=0, line=240, jc="both", mark=rpr(16)))
    out.append(para("", before=0, after=100, line=240))
    return out


def statement(title: str, rs: list[dict]) -> list[str]:
    return [para(run(title, size=20), keep_next=1, widow=1, before=240, after=60, line=240,
                 ind={"left": 0, "right": 0, "firstLine": 0}, jc="center"),
            para(runs_xml(rs, 20), widow=1, before=0, after=0, line=240,
                 ind={"left": 0, "right": 0, "firstLine": 0}, jc="both")]


# ------------------------------------------------------------------ page-wide floats
# Word has no floats: a page-wide figure or table is a one-column block between two-column parts,
# and it sits where it is placed in the text. A placement maps each page-wide float to the position
# in the text (index into the flow without floats) before which it is inserted; place_floats.py picks
# positions that leave no half-empty columns. Only the position changes, never the content.
def split_floats(blocks: list[dict]):
    flow, floats = [], []
    for b in blocks:
        if b["type"] in ("figure", "table") and b["width"] == "page":
            floats.append((f"{b['type']} {b['num']}", b, len(flow)))
        else:
            flow.append(b)
    return flow, floats


def merge_floats(flow: list[dict], floats: list, placement: dict | None) -> list[dict]:
    pos = {key: (placement or {}).get(key, default) for key, _, default in floats}
    out = []
    for i in range(len(flow) + 1):
        out += [fb for key, fb, _ in floats if pos[key] == i]
        if i < len(flow):
            out.append(flow[i])
    return out


_PREP: dict = {}


def render_figures(blocks: list[dict]) -> None:
    """PNG of each figure at DPI for its printed width, from the vector PDF in results/figures."""
    FIGDIR.mkdir(parents=True, exist_ok=True)
    for b in blocks:
        if b["type"] != "figure":
            continue
        name = Path(b["file"]).stem
        pdf, png = REPO / "results" / "figures" / f"{name}.pdf", FIGDIR / f"{name}.png"
        if png.exists() and png.stat().st_mtime >= pdf.stat().st_mtime:
            continue
        width_in = (FULL_W if b["width"] == "page" else COL_W) / 1440 * (b.get("scale") or 1.0)
        subprocess.run(["pdftoppm", "-png", "-singlefile", "-scale-to-x", str(round(width_in * DPI)),
                        "-scale-to-y", "-1", str(pdf), str(png.with_suffix(""))], check=True)


def export_figure_files(blocks: list[dict]) -> None:
    """The figures as separate vector files, named as the template asks: first five letters of the
    first author's last name + figure number (chaud1.pdf, ...)."""
    out = WORK / "figures"
    out.mkdir(exist_ok=True)
    for b in blocks:
        if b["type"] == "figure":
            shutil.copyfile(REPO / "results" / "figures" / f"{Path(b['file']).stem}.pdf", out / f"chaud{b['num']}.pdf")


def to_pdf(docx: Path) -> Path:
    """Render the Word file with LibreOffice (its fonts have the same metrics as Word's)."""
    cmd = shlex.split(os.environ.get("SOFFICE", "soffice"))
    subprocess.run([*cmd, "--headless", "--convert-to", "pdf", "--outdir", str(docx.parent), str(docx)],
                   check=True, capture_output=True, timeout=600)
    return docx.with_suffix(".pdf")


def prepare():
    """Paper content, as paper/build.py builds it (cached)."""
    if not _PREP:
        values = B.compute_values()
        md = (REPO / "paper" / "manuscript.md").read_text()
        md = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], md)
        doc = B.number(B.parse(md))
        wb = B.blocks_for_word(doc)
        omml = B.omml_equations([b.get("word_latex", b["latex"]) for b in doc["blocks"] if b["type"] == "equation"])
        flow, floats = split_floats(wb["blocks"])
        render_figures(wb["blocks"])
        _PREP.update(doc=doc, wb=wb, omml=omml, flow=flow, floats=floats)
    return _PREP


# ------------------------------------------------------------------ assemble
def build(placement: dict | None = None, out: Path = OUT) -> None:
    global rels
    rels = Rels()
    MEDIA.clear()
    _docpr[0] = 1000
    P = prepare()
    doc, wb, omml = P["doc"], P["wb"], P["omml"]
    blocks = merge_floats(P["flow"], P["floats"], placement)
    meta = doc["meta"]
    aff = meta["affiliation"]
    assert DEPT.replace(", Lahore, Pakistan", "") in aff and "hamzach3163@gmail.com" in aff and "abqa.javed@uet.edu.pk" in aff
    assert FUNDING in meta["thanks"] and "Corresponding author: Hamza Tahir Chaudhary" in meta["thanks"]
    note = re.search(r"\[AUTHOR:[^\]]*\]", aff).group(0)

    # ---- title block (one column, as in the template)
    X = [para(run(wb["title"], size=48), style="Title", before=0, after=0, jc="center", mark=rpr(48)),
         para(run(AUTHORS_LINE, size=22), before=240, after=0, ind={"left": 0, "right": 0, "firstLine": 0},
              jc="center", mark=rpr(22)),
         para("", ind={"left": 744, "right": 799, "firstLine": 0}, jc="center")]
    for k, line in enumerate(AFFIL_LINES):
        content = run(line, size=20)
        if k == len(AFFIL_LINES) - 1:
            content += run(" ", size=20) + runs_xml(text_runs(note, doc), 20)
        X.append(para(content, ind={"left": 100, "right": 39, "firstLine": 240}, jc="both"))
    X.append(para(run(CORR_LINE, size=20), ind={"left": 100, "right": 39, "firstLine": 240}, jc="both"))
    X.append(para("", ind={"left": 100, "right": 39, "firstLine": 240}, jc="both"))
    first_sect = ('<w:sectPr><w:headerReference w:type="default" r:id="rId12"/>'
                  '<w:headerReference w:type="first" r:id="rId13"/><w:footerReference w:type="first" r:id="rId14"/>'
                  + PAGE + f'<w:pgNumType w:start="1"/><w:cols w:space="{GAP}"/><w:titlePg/></w:sectPr>')
    # the dates line ends the one-column block; its spacing stands in for the template's blank line
    X.append(para(run(RECEIVED, size=20, b=1), before=0, after=200, ind={"left": 100, "right": 39, "firstLine": 240},
                  jc="both", mark=rpr(20, b=1), sect=first_sect))

    # ---- abstract and index terms (start of the two-column part)
    cur: list[str] = []
    cur.append(para(run("Abstract", size=18, b=1, i=1) + run("\u2014", size=18, b=1)
                    + runs_xml(wb["abstract"], 18, {"b": 1}), widow=1, before=20, after=0, line=240,
                    ind={"left": 0, "right": 0, "firstLine": 202}, jc="both", mark=rpr(18, b=1)))
    cur.append(para("", before=0, after=0, line=240, mark=rpr(18)))
    cur.append(para(run("Index Terms", size=18, b=1, i=1) + run("\u2014", size=18, b=1)
                    + runs_xml(text_runs(KEYWORDS, doc), 18, {"b": 1}), widow=1, before=0, after=0, line=240,
                    ind={"left": 0, "right": 0, "firstLine": 202}, jc="both", mark=rpr(18, b=1)))
    cur.append(para("", before=0, after=0, line=240, mark=rpr(18)))

    n_sections = [1]   # sections closed so far (the title block)

    def close_columns(elements: list[str]) -> None:
        X.extend(elements)
        X.append(tiny_break(2, first_page=(n_sections[0] == 1)))
        n_sections[0] += 1

    back: dict[str, list] = {}
    mode, drop_done = "body", False
    eq_k = 0
    for b in blocks:
        t = b["type"]
        if t == "section":
            if b.get("num") is None:            # Acknowledgment, Data Availability -> end statements
                mode = b["title"]
                back[mode] = []
                continue
            cur.append(heading1(b["title"]))
            continue
        if mode != "body":
            assert t == "para", (mode, t)
            back[mode].append(b["runs"])
            continue
        if t == "subsection":
            cur.append(heading2(b["title"]))
        elif t == "para":
            if not drop_done:
                cur.extend(drop_cap(b["runs"]))
                drop_done = True
            else:
                cur.append(body_para(b["runs"]))
        elif t == "bullets":
            cur.extend(bullets(b["items"]))
        elif t == "equation":
            cur.append(equation(omml[eq_k], b["num"]))
            eq_k += 1
        elif t in ("figure", "table"):
            parts = figure(b) if t == "figure" else table(b)
            if b["width"] == "page":           # page-wide: a one-column block between two-column parts
                close_columns(cur)
                cur = []
                X.extend(parts)
                X.append(tiny_break(1))
                n_sections[0] += 1
            else:
                cur.extend(parts)
        else:
            raise SystemExit(f"unexpected block {t}")
    assert eq_k == len(omml)

    # ---- end statements, in the template's order; the AI Use Statement directly before References
    ack = back.pop("Acknowledgment")
    data = back.pop("Data Availability")
    assert not back and len(ack) == 1 and len(data) == 1
    ai = [dict(r) for r in ack[0]]
    assert sum(AI_TOOL_OLD in r["t"] for r in ai) == 1
    assert sum("; they reviewed" in r["t"] for r in ai) == 1
    for r in ai:
        # tool version (AI policy), and "the authors" instead of "they" so it cannot be misread as the tool
        r["t"] = r["t"].replace(AI_TOOL_OLD, AI_TOOL_NEW).replace("; they reviewed", "; the authors reviewed")
    S = text_runs
    cur += statement("FUNDING STATEMENT", S(FUNDING, doc))
    cur += statement("CONFLICTS OF INTEREST",
                     S("The authors declare no conflicts of interest to report regarding the present study.", doc))
    cur += statement("AUTHOR CONTRIBUTIONS", S(CONTRIB, doc))
    cur += statement("INSTITUTIONAL REVIEW BOARD STATEMENT", S("Not applicable.", doc))
    cur += statement("INFORMED CONSENT STATEMENT", S("Not applicable.", doc))
    cur += statement("DATA AVAILABILITY STATEMENT", data[0])
    cur += statement("CONSENT FOR PUBLICATION", S("All authors have read and approved the final version of the "
                                                  "manuscript and consent to its publication.", doc))
    cur += statement("AI USE STATEMENT", ai)

    cur.append(para(run("References", size=20, sc=1), keep_next=1, widow=1, before=240, after=80, line=240,
                    ind={"left": 0, "right": 0, "firstLine": 0}, jc="center", mark=rpr(20, sc=1)))
    for k, r in enumerate(wb["refs"], 1):
        assert r["num"] == k
        long_url = any(x.get("link") and not x["link"].startswith(("https://doi.org/", "https://arxiv.org/"))
                       for x in r["runs"])
        cur.append(para(runs_xml(r["runs"], 16), widow=1, num=(2, 0), before=0, after=0, line=240,
                        ind={"left": 360, "right": 0, "hanging": 360}, jc="left" if long_url else "both",
                        mark=rpr(16)))
    close_columns(cur)
    X.append(para("", before=0, after=0, line=20, rule="exact", mark=rpr(2)))   # balances the last page
    final_sect = ('<w:sectPr><w:type w:val="continuous"/>' + PAGE + f'<w:cols w:space="{GAP}"/></w:sectPr>')

    write_package("".join(X), final_sect, wb, out)


LICENSE = ("This work is licensed under a Creative Commons Attribution-ShareAlike 4.0 International License, "
           "which permits unrestricted use, distribution, and reproduction in any medium, provided the original "
           "work is properly cited.")


def license_footer(tpl: str) -> str:
    """First-page footer: the journal's CC BY-SA logo and licence line. The template draws them as floating
    boxes that hang below the page edge, and its 0.5-in text box is too small for the text, so the last
    line is cut off. Same logo and wording, set in a borderless one-row table that fits the bottom margin."""
    head = tpl[: tpl.index(">", tpl.index("<w:ftr")) + 1]
    with zipfile.ZipFile(TEMPLATE) as z:
        w, h = Image.open(io.BytesIO(z.read("word/media/image3.png"))).size
    cy = round(0.28 * 914400)
    cx = round(cy * w / h)
    logo = ('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
            '<wp:docPr id="2001" name="Creative Commons License" descr="Creative Commons BY-SA license"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic><pic:nvPicPr><pic:cNvPr id="2001" name="image3.png"/><pic:cNvPicPr/></pic:nvPicPr>'
            '<pic:blipFill><a:blip r:embed="rId6"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            "</wp:inline></w:drawing></w:r>")
    logo_w = 1250
    text_w = FULL_W - logo_w
    cell = lambda width, content, left=0: (  # noqa: E731
        f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/><w:tcMar><w:left w:w="{left}" w:type="dxa"/></w:tcMar>'
        '<w:vAlign w:val="center"/></w:tcPr>' + content + "</w:tc>")
    p_logo = para(logo, before=0, after=0, line=240, jc="left")
    p_text = para(run(LICENSE, size=15, font="Arial"), before=0, after=0, line=240, jc="left", mark=rpr(15, font="Arial"))
    tbl = (f'<w:tbl><w:tblPr><w:tblW w:w="{FULL_W}" w:type="dxa"/>'
           '<w:tblBorders><w:top w:val="nil"/><w:left w:val="nil"/><w:bottom w:val="nil"/><w:right w:val="nil"/>'
           '<w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders><w:tblLayout w:type="fixed"/>'
           '<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="0" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/>'
           '<w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr>'
           f'<w:tblGrid><w:gridCol w:w="{logo_w}"/><w:gridCol w:w="{text_w}"/></w:tblGrid>'
           f'<w:tr><w:trPr><w:cantSplit/></w:trPr>{cell(logo_w, p_logo)}{cell(text_w, p_text, 100)}</w:tr></w:tbl>')
    tail = para("", before=0, after=0, line=20, rule="exact", mark=rpr(2))
    return head + tbl + tail + "</w:ftr>"


def write_package(body: str, final_sect: str, wb: dict, out: Path) -> None:
    with zipfile.ZipFile(TEMPLATE) as z:
        files = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    doc_xml = files["word/document.xml"].decode()
    head = doc_xml[: doc_xml.index("<w:body>") + len("<w:body>")]
    files["word/document.xml"] = (head + body + final_sect + "</w:body></w:document>").encode()

    # relationships: keep the template's parts, drop its sample content (equation objects, sample links)
    rel = files["word/_rels/document.xml.rels"].decode()
    keep = []
    for m in re.finditer(r"<Relationship [^>]*/>", rel):
        r = m.group(0)
        if re.search(r'/(hyperlink|oleObject|footnotes)"', r) or 'Target="media/' in r:
            continue
        keep.append(r)
    files["word/_rels/document.xml.rels"] = (
        rel[: rel.index("<Relationship ")] + "".join(keep) + rels.xml() + "</Relationships>").encode()
    # first-page header: the template's example issue details become placeholders the journal fills in
    hdr = files["word/header2.xml"].decode()
    assert hdr.count(HEADER_OLD) == 1
    files["word/header2.xml"] = hdr.replace(HEADER_OLD, HEADER_NEW).encode()
    files["word/footer1.xml"] = license_footer(files["word/footer1.xml"].decode()).encode()
    for n in [n for n in files if n.startswith("word/embeddings/") or n.endswith(".wmf") or n == "word/footnotes.xml"]:
        del files[n]
    ct = files["[Content_Types].xml"].decode()
    ct = re.sub(r'<Override ContentType="[^"]*" PartName="/word/footnotes.xml"/>', "", ct)
    files["[Content_Types].xml"] = ct.encode()

    # bullet list numbering (the template has none)
    num = files["word/numbering.xml"].decode()
    absnum = ('<w:abstractNum w:abstractNumId="50"><w:multiLevelType w:val="singleLevel"/>'
              '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="\u2022"/>'
              '<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="300" w:hanging="200"/></w:pPr>'
              f'<w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/></w:rPr></w:lvl></w:abstractNum>')
    i = num.index("<w:num ")
    num = num[:i] + absnum + num[i:]
    num = num.replace("</w:numbering>", '<w:num w:numId="50"><w:abstractNumId w:val="50"/></w:num></w:numbering>')
    files["word/numbering.xml"] = num.encode()

    for name, path in MEDIA.items():
        files[f"word/media/{name}"] = path.read_bytes()

    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    files["docProps/core.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{esc(wb['title'])}</dc:title><dc:creator>Hamza Tahir Chaudhary; Abqa Javed</dc:creator>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified></cp:coreProperties>').encode()

    out.parent.mkdir(parents=True, exist_ok=True)
    order = ["[Content_Types].xml", "_rels/.rels"] + sorted(n for n in files if n not in ("[Content_Types].xml", "_rels/.rels"))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n in order:
            z.writestr(n, files[n])


if __name__ == "__main__":
    import json
    placement_file = WORK / "placement.json"
    placement = json.loads(placement_file.read_text()) if placement_file.exists() else None
    build(placement)
    export_figure_files(prepare()["wb"]["blocks"])
    print("wrote", OUT.relative_to(REPO), f"({OUT.stat().st_size / 1e6:.2f} MB) and figures/chaud*.pdf")
    if "--pdf" in sys.argv[1:]:
        print("wrote", to_pdf(OUT).relative_to(REPO))
