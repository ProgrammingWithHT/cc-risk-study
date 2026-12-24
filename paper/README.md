# Manuscript

* `manuscript.md` — the single source of the paper. Numbers are written as `{{name}}` and
  filled from `../results/summary.json` by `values.py`; tables are generated from the result files.
* `build.py` — writes `latex/main.tex` (IEEEtran journal, two columns) and
  `word/manuscript.docx` (two columns; equations converted to editable Word math with pandoc).
  `python build.py --pdf` also compiles `latex/main.pdf`.
* `build_docx.js` — the Word layout (needs Node.js and the `docx` package: `npm install docx`).

Requirements: Python with pandas, pandoc, Node.js with `docx`, and pdflatex for the PDF.

To submit with LaTeX, upload the `latex/` folder (main.tex, IEEEtran.cls, figures/).

`ijeet/` is the version for the journal the paper is submitted to (IJEET): the same paper in the
journal's Word template, with its end statements and AI Use Statement. See `ijeet/README.md`.
Red `[AUTHOR: ...]` notes mark details only the author can supply.
