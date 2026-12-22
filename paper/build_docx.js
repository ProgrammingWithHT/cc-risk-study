// Word version of the manuscript in IEEE two-column layout, from paper/build/blocks.json.
// Usage: node build_docx.js blocks.json out.docx   (called by paper/build.py)
// Display equations are written as placeholders and replaced with Office Math by build.py.
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType,
  AlignmentType, BorderStyle, SectionType, TabStopType, Tab, Header, PageNumber, LevelFormat,
  VerticalAlign, ExternalHyperlink,
} = require("docx");

const [, , SRC, OUT] = process.argv;
const doc = JSON.parse(fs.readFileSync(SRC, "utf8"));
const FONT = "Times New Roman";
const RED = "C00000";
const COL_W = 5040;    // 3.5 in column
const FULL_W = 10440;  // 7.25 in text width
const GAP = 360;       // 0.25 in column gap

// ---------------------------------------------------------------- runs
const LINK = "0D338C";  // same dark blue as the PDF links
function runs(list, size = 20, extra = {}) {
  return (list || []).map((r) => {
    const run = new TextRun({
      text: r.t, font: r.mono ? "Courier New" : FONT, size: r.mono ? size - 2 : size,
      bold: !!(r.b || extra.bold), italics: !!(r.i || extra.italics),
      color: r.red ? RED : (r.link ? LINK : undefined),
      subScript: !!r.sub, superScript: !!r.sup, smallCaps: !!extra.smallCaps,
    });
    // DOIs, arXiv IDs and URLs become clickable links (Ctrl+click in Word).
    return r.link ? new ExternalHyperlink({ link: r.link, children: [run] }) : run;
  });
}
const plain = (t, size = 20, o = {}) => new TextRun({ text: t, font: FONT, size, ...o });

// ---------------------------------------------------------------- blocks
const body = (rs, o = {}) => new Paragraph({
  alignment: AlignmentType.JUSTIFIED, indent: { firstLine: o.noIndent ? 0 : 202 },
  spacing: { after: 0, line: 240 }, children: runs(rs, 20), ...(o.p || {}),
});
const heading = (b) => new Paragraph({
  alignment: AlignmentType.CENTER, keepNext: true, keepLines: true, spacing: { before: 240, after: 100 },
  children: [plain(b.num ? `${b.num}. ${b.title}` : b.title, 20, { smallCaps: true })],
});
const subheading = (b) => new Paragraph({
  keepNext: true, keepLines: true, spacing: { before: 140, after: 60 },
  children: [plain(`${b.num}. ${b.title}`, 20, { italics: true })],
});
function equation(b) {
  return new Paragraph({
    tabStops: [{ type: TabStopType.CENTER, position: COL_W / 2 }, { type: TabStopType.RIGHT, position: COL_W }],
    spacing: { before: 100, after: 100 }, keepLines: true,
    children: [plain("", 20, { children: [new Tab()] }), plain(`EQPLACEHOLDER${b.num}`, 20),
               plain("", 20, { children: [new Tab(), `(${b.num})`] })],
  });
}
function pngSize(file) {
  const buf = fs.readFileSync(file);
  return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) };
}
function figure(b) {
  const { w, h } = pngSize(b.file);
  const full = b.width === "page";
  const width = Math.round((full ? 690 : 336) * (b.scale || 1));   // px at 96 dpi
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 },
      children: [new ImageRun({ type: "png", data: fs.readFileSync(b.file),
                                transformation: { width, height: Math.round(width * h / w) } })] }),
    new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 160 },
      children: [plain(`Fig. ${b.num}. `, 16), ...runs(b.caption, 16)] }),
  ];
}
const NONE = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const RULE = { style: BorderStyle.SINGLE, size: 8, color: "000000" };
const THIN = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
function cell(rs, width, align, o = {}) {
  return new TableCell({
    width: { size: width, type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER,
    margins: { top: 20, bottom: 20, left: 50, right: 50 }, columnSpan: o.span,
    borders: { top: o.top || NONE, bottom: o.bottom || NONE, left: NONE, right: NONE },
    children: [new Paragraph({ keepNext: !!o.keep, keepLines: true,
      alignment: align === "l" ? AlignmentType.LEFT : align === "r" ? AlignmentType.RIGHT : AlignmentType.CENTER,
      children: runs(rs, 16, o.italics ? { italics: true } : {}) })],
  });
}
function table(b) {
  const W = b.width === "page" ? FULL_W : COL_W;
  const total = b.widths.reduce((a, x) => a + x, 0);
  const widths = b.widths.map((x) => Math.floor(W * x / total));
  widths[widths.length - 1] += W - widths.reduce((a, x) => a + x, 0);
  const align = (b.align || b.cols.replace(/[^lcr]/g, "")).split("");
  const out = [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 160, after: 0 },
      children: [plain(`TABLE ${b.num}`, 16)] }),
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { after: 80 },
      children: runs(b.caption, 16, { smallCaps: true }) }),
  ];
  const rows = [new TableRow({ tableHeader: true, cantSplit: true,
    children: b.header.map((c, j) => cell(c, widths[j], align[j], { top: RULE, bottom: THIN, keep: true })) })];
  const last = b.rows.length - 1;
  b.rows.forEach((r, i) => {
    const o = { bottom: i === last ? RULE : undefined, keep: i !== last || !!b.note };
    if (r.group) rows.push(new TableRow({ cantSplit: true, children: [cell(r.group, W, "l", { ...o, span: widths.length, italics: true })] }));
    else rows.push(new TableRow({ cantSplit: true, children: r.cells.map((c, j) => cell(c, widths[j], align[j], o)) }));
  });
  out.push(new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: widths, rows,
    alignment: AlignmentType.CENTER,
    borders: { top: NONE, bottom: NONE, left: NONE, right: NONE, insideHorizontal: NONE, insideVertical: NONE } }));
  if (b.note) out.push(new Paragraph({ spacing: { before: 40 }, keepLines: true, children: runs(b.note, 14) }));
  out.push(new Paragraph({ spacing: { after: 100 }, children: [] }));
  return out;
}

// ---------------------------------------------------------------- sections
const page = { size: { width: 12240, height: 15840 },
               margin: { top: 1080, bottom: 1080, left: 900, right: 900, header: 540, footer: 540 } };
const header = () => new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
  children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16 })] })] });
const sections = [];
const push = (children, cols, first = false) => {
  if (!children.length) return;
  sections.push({ properties: { ...(first ? {} : { type: SectionType.CONTINUOUS }), page,
                                column: { count: cols, space: GAP, equalWidth: true } },
                  headers: { default: header() }, children });
};

const authors = doc.authors.split(", ");
const names = authors.length > 2 ? authors.slice(0, -1).join(", ") + ", and " + authors[authors.length - 1] : authors.join(" and ");
push([
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 200 }, children: [plain(doc.title, 44)] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [plain(names, 22)] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 }, children: runs(doc.affiliation, 16) }),
  ...(doc.thanks.length ? [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: runs(doc.thanks, 16) })] : []),
], 1, true);

let cur = [
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 }, children: [
    plain("Abstract", 18, { bold: true, italics: true }), plain("—", 18, { bold: true }), ...runs(doc.abstract, 18, { bold: true })] }),
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 120 }, children: [
    plain("Index Terms", 18, { bold: true, italics: true }), plain("—", 18, { bold: true }), ...runs(doc.keywords, 18, { bold: true })] }),
];
let listInstance = 0;
const blocks = doc.blocks;
for (let k = 0; k < blocks.length; k++) {
  const b = blocks[k];
  switch (b.type) {
    case "section": cur.push(heading(b)); break;
    case "subsection": cur.push(subheading(b)); break;
    case "para": cur.push(body(b.runs)); break;
    case "bullets":
    case "numbered":
      listInstance += 1;
      for (const it of b.items) cur.push(new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 20 },
        numbering: { reference: b.type, level: 0, instance: listInstance }, children: runs(it) }));
      break;
    case "equation": cur.push(equation(b)); break;
    case "figure":
    case "table":
      if (b.width === "page") {               // full-width float: close the columns, one-column block
        push(cur, 2);
        push(b.type === "figure" ? figure(b) : table(b), 1);
        cur = [];
      } else cur.push(...(b.type === "figure" ? figure(b) : table(b)));
      break;
    default: break;
  }
}
cur.push(heading({ title: "References" }));
for (const r of doc.refs) cur.push(new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 30 },
  indent: { left: 400, hanging: 400 }, tabStops: [{ type: TabStopType.LEFT, position: 400 }],
  children: [plain(`[${r.num}]`, 16), plain("", 16, { children: [new Tab()] }), ...runs(r.runs, 16)] }));
push(cur, 2);
push([new Paragraph({ children: [] })], 1);   // balances the columns on the last page

const document = new Document({
  creator: doc.authors, title: doc.title,
  styles: { default: { document: { run: { font: FONT, size: 20 } } } },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 300, hanging: 200 } } } }] },
    { reference: "numbered", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1)", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 340, hanging: 260 } } } }] },
  ] },
  sections,
});
Packer.toBuffer(document).then((buf) => {
  fs.writeFileSync(OUT, buf);
  console.log("sections:", sections.length, "bytes:", buf.length);
});
