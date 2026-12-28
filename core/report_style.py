"""Visual profile derived from the supplied BG45 Word report.

This is presentation only. No historic report text, charts, values, branding
or acceptance statements are embedded. The calculation report stays source-gated.
"""
from docx.shared import Pt, Twips, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree

CHAPTERS = (
    "Design Criteria, Design Loads and Load Combinations",
    "Structural System and Analysis Model",
    "Section Properties",
    "Prestress Losses",
    "Analysis Results",
    "ULS Flexural Design",
    "ULS Shear and Torsion Design",
    "SLS Stress Check",
    "Deflection Check",
)
# Presentation scope only. Engineering results and source gates are invariant.
REPORT_MODES = {
    "compact": ("Compact Report", "25–30"),
    "standard": ("Standard Design Report", "40–50"),
    "detailed": ("Detailed Report", "60–80"),
}

def report_mode(doc):
    # The mode is also persisted as Word category metadata for traceability.
    return doc.core_properties.category if doc.core_properties.category in REPORT_MODES else "standard"

CONTENT_WIDTH = (11909 - 1440 - 1008) / 1440
BLUE = "#19496e"
ENVELOPE_BLUE = "#173f91"
ENVELOPE_FILL = "#87e9f5"
LIMIT_ORANGE = "#c97825"


def _color(value):
    return RGBColor.from_string(value)


def _border(paragraph, color, style="single", size=6):
    ppr = paragraph._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    for key, val in (("val", style), ("sz", str(size)), ("color", color), ("space", "3")):
        b.set(qn("w:" + key), val)
    bdr.append(b)
    ppr.append(bdr)


def apply_profile(doc, project, *, mode="standard"):
    if mode not in REPORT_MODES:
        raise ValueError("Unknown report mode.")
    doc.core_properties.category = mode
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Twips(11909), Twips(16834)
    sec.left_margin, sec.right_margin = Twips(1440), Twips(1008)
    sec.top_margin = sec.bottom_margin = Twips(1080)
    sec.header_distance = sec.footer_distance = Twips(706)
    settings = {
        "Normal": (9.5, "000000", False, 0, .9, 1.0),
        "Title": (12, "1F4E79", True, 0, 8, 1.0),
        "Heading 1": (14, "1F4E79", True, 9, 3.5, 1.0),
        "Heading 2": (12, "2E74B5", True, 6.5, 2.25, 1.0),
        "Heading 3": (10.5, "1F4E79", True, 4, 1.25, 1.0),
        "Caption": (8.5, "444444", False, 2, 3, 1.0),
        "Header": (7, "8497B0", True, 0, 0, 1.0),
        "Footer": (7, "8497B0", False, 0, 0, 1.0),
    }
    # Match the reference's sans-serif font metadata and defaults. Word with
    # Tahoma installed uses Tahoma; renderers without it may substitute.
    default_rpr=doc.styles.element.xpath("./w:docDefaults/w:rPrDefault/w:rPr")[0]
    for child in default_rpr:
        if child.tag==qn("w:rFonts"):
            child.attrib.clear()
            for attr in ("ascii","hAnsi","eastAsia","cs"):child.set(qn("w:"+attr),"Tahoma")
        elif child.tag in (qn("w:sz"),qn("w:szCs")):child.set(qn("w:val"),"19")
    fontpart=doc.part.part_related_by(RT.FONT_TABLE)
    root=etree.fromstring(fontpart.blob)
    if not root.xpath("w:font[@w:name='Tahoma']",namespaces={"w":root.nsmap["w"]}):
        font=OxmlElement("w:font");font.set(qn("w:name"),"Tahoma")
        for key,val in (("panose1","020B0604030504040204"),("charset","00"),("family","swiss"),("pitch","variable")):
            element=OxmlElement("w:"+key);element.set(qn("w:val"),val);font.append(element)
        root.append(font)
        fontpart._blob=etree.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True)
    for name, (size, color, bold, before, after, line) in settings.items():
        st = doc.styles[name]
        st.font.name = "Tahoma"
        fonts = st.element.get_or_add_rPr().rFonts
        for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn("w:" + attr), None)
        for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
            fonts.set(qn("w:" + attr), "Tahoma")
        st.font.size, st.font.color.rgb, st.font.bold = Pt(size), _color(color), bold
        pf = st.paragraph_format
        pf.space_before, pf.space_after, pf.line_spacing = Pt(before), Pt(after), line
    for b in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr"):
        b.getparent().remove(b)
    doc.styles["Header"].paragraph_format.tab_stops.clear_all()
    name = str(project.get("name") or "Project")
    h = sec.header.paragraphs[0]
    h.paragraph_format.tab_stops.add_tab_stop(Inches(CONTENT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    h.add_run("STRUCTURAL DESIGN CALCULATION\t")
    h.add_run(f"| {name} | PT Segmental Box Girder")
    h2 = sec.header.add_paragraph(style="Header")
    h2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    h2.add_run(str(project.get("bridge_object") or ""))
    _border(h2, "4472C4", "thickThinSmallGap", 18)
    f = sec.footer.paragraphs[0]
    f.alignment = WD_ALIGN_PARAGRAPH.CENTER
    f.add_run("DRAFT — NOT FOR CONSTRUCTION     Page ")
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    f._p.append(fld)


def contents_page(doc):
    p = doc.add_heading("TABLE OF CONTENTS", 0)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(18)
    mode = report_mode(doc)
    doc.add_paragraph(REPORT_MODES[mode][0], style="Title")
    doc.add_paragraph("Presentation scope only. Calculation results, source gates, and engineering limitations are unchanged. Actual page count depends on available project inputs and results.", style="Caption")
    doc.add_paragraph("Design Review Summary — readiness, governing reviews and source reconciliation",style="Caption")
    for number, label in enumerate(CHAPTERS, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(.5)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(1.0))
        p.paragraph_format.space_after = Pt(7)
        p.add_run(f"Chapter {number}\t{label}").bold = True
    if mode=="detailed":
        p=doc.add_paragraph("Appendix A — Imported force extrema by output case")
        p.paragraph_format.left_indent=Inches(.5)


def chapter(doc, number):
    p = doc.add_heading(f"Chapter {number} {CHAPTERS[number-1]}", 1)
    p.paragraph_format.page_break_before = (number == 1 or report_mode(doc) != "compact")
    _border(p, "B4C6E7", size=4)
    return p


def response_axes(ax, ylabel, xlabel="Station (m)"):
    """Plot conventions only — not a recreation of the CSI application UI."""
    ax.set_facecolor("white")
    ax.set_axisbelow(True)
    ax.grid(True, color="#d9dfe5", linewidth=.65, linestyle=":")
    for spine in ax.spines.values():
        spine.set_color("#74818e")
        spine.set_linewidth(.65)
    ax.tick_params(colors="#444444", labelsize=8)
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel(ylabel, fontsize=9)
