import os
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import RGBColor
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docxtpl import DocxTemplate

from app.schemas import ResumeStructured


TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "templates"
TEMPLATE_PATH = TEMPLATE_DIR / "resume_template.docx"


def _set_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tc_pr.append(shd)


def _apply_font_doc(doc: Document, font_name: str = "Arial", font_size_pt: int = 10) -> None:
    styles = doc.styles
    if "Normal" in styles:
        normal = styles["Normal"]
        normal.font.name = font_name
        normal.font.size = Pt(font_size_pt)
        normal._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)

    for p in doc.paragraphs:
        for r in p.runs:
            r.font.name = font_name
            r.font.size = Pt(font_size_pt)
            r._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.name = font_name
                        r.font.size = Pt(font_size_pt)
                        r._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)


def ensure_template_exists() -> Path:
    TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)

    doc = Document()
    _apply_font_doc(doc)

    tbl = doc.add_table(rows=16, cols=3)
    tbl.style = "Table Grid"

    def merge_row_full(row_idx: int):
        c = tbl.cell(row_idx, 0)
        c.merge(tbl.cell(row_idx, 2))
        return c

    def merge_value_2cols(row_idx: int):
        return tbl.cell(row_idx, 1).merge(tbl.cell(row_idx, 2))

    hdr0 = merge_row_full(0)
    _set_cell_shading(hdr0, "9DC3E6")
    p0 = hdr0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r0 = p0.add_run("Candidate Submittal Cover Page")
    r0.bold = True

    cover_labels = [
        "Candidate Name:",
        "Phone Number:",
        "Email Address:",
        "Current location:",
        "Willing to Relocate?",
        "Former TCS employee /\ncontractor?\n(Please specify employment type and when)",
    ]
    cover_values = [
        "{{ name }}",
        "{{ phone }}",
        "{{ email }}",
        "{{ location }}",
        "{{ willing_to_relocate }}",
        "{{ former_tcs_employee_or_contractor }}",
    ]
    for i, (l, v) in enumerate(zip(cover_labels, cover_values), start=1):
        left = tbl.cell(i, 0)
        left.text = l
        _set_cell_shading(left, "D9EAF7")
        merge_value_2cols(i).text = v

    hdr1 = merge_row_full(7)
    _set_cell_shading(hdr1, "9DC3E6")
    p1 = hdr1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p1.add_run("General Interview Availability")
    r1.bold = True

    instr = merge_row_full(8)
    _set_cell_shading(instr, "9DC3E6")
    pi = instr.paragraphs[0]
    pi.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ri1 = pi.add_run(
        ' (ex. “Candidate is available every day during their lunch 12pm-1pm EST” OR “Candidate is available after 5pm EST everyday”)\n'
    )
    ri1.bold = True
    ri2 = pi.add_run("INCLUDE TIMEZONE")
    ri2.bold = True
    ri2.font.color.rgb = RGBColor(0xFF, 0x00, 0x00)

    left_av = tbl.cell(9, 0)
    left_av.text = "Candidate’s General\nAvailability:"
    _set_cell_shading(left_av, "D9EAF7")
    merge_value_2cols(9).text = "{{ interview_availability }}"

    hdr2 = merge_row_full(10)
    _set_cell_shading(hdr2, "9DC3E6")
    p2 = hdr2.paragraphs[0]
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run("Relevant Skills")
    r2.bold = True

    tbl.cell(11, 0).text = "Mandatory Skills\n(As listed in JD)"
    tbl.cell(11, 1).text = "# of Years\nExperience"
    tbl.cell(11, 2).text = "Candidate’s relevant hands-on\nexperience"
    for c in tbl.rows[11].cells:
        _set_cell_shading(c, "D9EAF7")
        if c.paragraphs:
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    for idx in range(1, 5):
        r = 11 + idx
        tbl.cell(r, 0).text = "{{ relevant_skill_" + str(idx) + "_skill }}"
        tbl.cell(r, 1).text = "{{ relevant_skill_" + str(idx) + "_years_required }}"
        tbl.cell(r, 2).text = "{{ relevant_skill_" + str(idx) + "_years_hands_on }}"

    title = doc.add_paragraph("{{ name }}")
    if title.runs:
        title.runs[0].bold = True

    doc.add_paragraph("{{ title }}")
    doc.add_paragraph("{{ email }}  |  {{ phone }}  |  {{ location }}")
    doc.add_paragraph("{{ links_line }}")

    doc.add_paragraph("")
    h1 = doc.add_paragraph("SUMMARY")
    if h1.runs:
        h1.runs[0].bold = True
    doc.add_paragraph("{{ summary }}")

    doc.add_paragraph("")
    h2 = doc.add_paragraph("SKILLS")
    if h2.runs:
        h2.runs[0].bold = True
    doc.add_paragraph("{{ skills_line }}")

    doc.add_paragraph("")
    h3 = doc.add_paragraph("EXPERIENCE")
    if h3.runs:
        h3.runs[0].bold = True
    doc.add_paragraph("{{ experience_block }}")

    doc.add_paragraph("")
    h4 = doc.add_paragraph("EDUCATION")
    if h4.runs:
        h4.runs[0].bold = True
    doc.add_paragraph("{{ education_block }}")

    _apply_font_doc(doc)
    doc.save(str(TEMPLATE_PATH))
    return TEMPLATE_PATH


def _fmt_experience(r: ResumeStructured) -> str:
    lines: list[str] = []
    for item in r.experience:
        header = " - ".join([p for p in [item.title, item.company] if p]).strip()
        meta = " | ".join([p for p in [item.location, f"{item.start}–{item.end}".strip("–")] if p]).strip()
        if header:
            lines.append(header)
        if meta:
            lines.append(meta)
        for h in item.highlights:
            h = (h or "").strip()
            if h:
                lines.append(f"• {h}")
        lines.append("")
    return "\n".join(lines).strip()


def _fmt_education(r: ResumeStructured) -> str:
    lines: list[str] = []
    for item in r.education:
        header = " - ".join([p for p in [item.degree, item.school] if p]).strip()
        meta = " | ".join([p for p in [item.location, f"{item.start}–{item.end}".strip("–")] if p]).strip()
        if header:
            lines.append(header)
        if meta:
            lines.append(meta)
        lines.append("")
    return "\n".join(lines).strip()


def render_resume_docx(structured: ResumeStructured, out_path: str) -> str:
    template_path = ensure_template_exists()
    tpl = DocxTemplate(str(template_path))

    links_line = " | ".join([l for l in structured.links if (l or "").strip()])
    skills_line = " · ".join([s for s in structured.skills if (s or "").strip()])

    context = {
        "name": structured.name,
        "email": str(structured.email or ""),
        "phone": structured.phone,
        "location": structured.location,
        "title": structured.title,
        "summary": structured.summary,
        "willing_to_relocate": structured.willing_to_relocate,
        "former_tcs_employee_or_contractor": structured.former_tcs_employee_or_contractor,
        "interview_availability": structured.interview_availability,
        "interview_timezone": structured.interview_timezone,
        "links_line": links_line,
        "skills_line": skills_line,
        "experience_block": _fmt_experience(structured),
        "education_block": _fmt_education(structured),
    }

    for i in range(1, 5):
        item = structured.relevant_skills[i - 1] if len(structured.relevant_skills) >= i else None
        context[f"relevant_skill_{i}_skill"] = (item.skill if item else "")
        context[f"relevant_skill_{i}_years_required"] = (item.years_required if item else "")
        context[f"relevant_skill_{i}_years_hands_on"] = (item.years_hands_on if item else "")

    tpl.render(context)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    tpl.save(out_path)

    doc = Document(out_path)
    _apply_font_doc(doc)
    doc.save(out_path)
    return out_path
