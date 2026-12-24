# IJEET journal version

The paper in the format of the *International Journal of Emerging Engineering and Technology*
(IJEET, E-ISSN 2958-3764), the journal it is submitted to.

* `Chaudhary_Javed_IJEET_Manuscript.docx`: the submission file, in the journal's Word template.
* `Chaudhary_Javed_IJEET_Manuscript.pdf`: the same paper as a PDF, rendered with LibreOffice.
  Word may place a figure a few lines differently.
* `figures/chaud1.pdf` to `chaud11.pdf`: the 11 figures as separate vector files, named as the
  template asks (first five letters of the first author's last name, then the figure number).
  They are copies of `results/figures/*.pdf`.
* `template/IJEET_Template_2026.docx`: the journal's template, linked from its
  [submissions page](https://grsh.org/journal1/index.php/ijeet/about/submissions).
* `build_ijeet.py`, `place_floats.py`, `placement.json`: how the files are made.

## What differs from the IEEE version

Text, numbers, tables, equations, figures and references are the same as in
`paper/manuscript.md`. Only what the journal asks for differs:

* **Title block:** one line per author with department and e-mail, a corresponding-author line,
  and the journal's date line. The dates and the header's volume, number, pages and year are
  placeholders that the journal fills in.
* **Keywords:** six, in alphabetical order (IJEET asks for 4 to 6).
* **End sections,** in the template's order: Funding, Conflicts of Interest, Author
  Contributions, Institutional Review Board, Informed Consent, Data Availability and Consent for
  Publication. The AI Use Statement comes directly before the References and names the tool, its
  version and what it was used for, as the IJEET AI policy requires. The Acknowledgment, which
  held only the AI statement, is gone.
* **Layout:** the template's fonts, columns, heading numbers, "Fig." captions and italic
  *et al.* Figures are embedded at 400 dpi (the journal asks for at least 300). Page-wide
  figures and tables are placed where they leave no half-empty columns (`placement.json`).
* **First-page footer:** the template's licence text did not fit its box and was cut off at the
  page edge. The same logo and wording now fit on the page, with the licence name written
  correctly (Attribution-ShareAlike 4.0).

## Rebuild

```bash
python paper/ijeet/build_ijeet.py --pdf     # or: make paper-ijeet
```

This needs what `paper/build.py` needs (Python with pandas, and pandoc), plus Pillow, poppler's
`pdftoppm` and, for `--pdf`, LibreOffice (set `SOFFICE` if `soffice` is not on the PATH).
After the text changes, `python paper/ijeet/place_floats.py` chooses new positions for the
page-wide figures and tables (needs pdfplumber and LibreOffice); then rebuild.
