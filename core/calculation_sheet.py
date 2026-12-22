"""Reusable spreadsheet-style, editable Word calculation rows.

Presentation layer only. Callers supply expressions, substitutions and
current solver results; no independent engineering decisions are made here.
"""
from docx.shared import Pt, Inches, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from core.report_style import CONTENT_WIDTH

HEADERS = ("Calculation", "Formula", "Substitution", "Result", "Unit")
WIDTHS = (1.13, 1.47, 2.48, .92, .57)
RESULT_SHADE = "E9F1F7"

def calculation_sheet(doc, rows):
    """Five native columns, fixed widths, repeated headers, no split rows.

    Rows contain (description, symbolic expression, numerical substitution,
    formatted result, units). Results are display-rounded only.
    """
    widths = [CONTENT_WIDTH * w / sum(WIDTHS) for w in WIDTHS]
    table = doc.add_table(rows=1, cols=len(HEADERS))
    table.style = "Table Grid"
    table.autofit = False
    for column, width in zip(table.columns, widths):
        column.width = Inches(width)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement("w:" + edge)
        for k, v in (("val", "single"), ("sz", "4"), ("color", "C6D0D8")):
            b.set(qn("w:" + k), v)
        borders.append(b)
    table._tbl.tblPr.append(borders)
    margins = OxmlElement("w:tblCellMar")
    for edge, val in (("top", "45"), ("bottom", "45"), ("left", "65"), ("right", "65")):
        m = OxmlElement("w:" + edge)
        m.set(qn("w:w"), val); m.set(qn("w:type"), "dxa")
        margins.append(m)
    table._tbl.tblPr.append(margins)
    def populate(row, values, header=False, last=False):
        if len(values) != len(HEADERS):
            raise ValueError("A calculation-sheet row requires exactly five cells.")
        trpr = row._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:cantSplit"))
        if header: trpr.append(OxmlElement("w:tblHeader"))
        for i, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
            cell.width = Inches(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell.text = str(value)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if i == 3 else WD_ALIGN_PARAGRAPH.CENTER if i == 4 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.06
            # Keep small sheets together; longer sheets flow by complete rows.
            p.paragraph_format.keep_with_next = header or (len(rows) <= 8 and not last)
            for run in p.runs:
                run.font.name = "Tahoma"
                run.font.size = Pt(9)
                run.bold = header or i == 3
                run.font.color.rgb = RGBColor.from_string("FFFFFF" if header else "1F4E79" if i == 3 else "202020")
            if header or i == 3:
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "1F4E79" if header else RESULT_SHADE)
                cell._tc.get_or_add_tcPr().append(shade)
    populate(table.rows[0], HEADERS, header=True)
    for j, values in enumerate(rows):
        populate(table.add_row(), values, last=j == len(rows)-1)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = Pt(3)
    spacer.paragraph_format.space_before = Pt(0)
    return table
