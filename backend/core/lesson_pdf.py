"""Render course modules (lessons) as PDF handouts, generated on request from course content."""
import re
from django.utils import timezone
from fpdf import FPDF
from fpdf.enums import XPos, YPos

NAVY = (15, 23, 42)
PRIMARY = (79, 70, 229)
MUTED = (100, 116, 139)

# Core PDF fonts are latin-1 only; map common typographic characters (often produced by AI) first.
_REPLACE = {
    '\u2013': '-', '\u2014': '-', '\u2012': '-', '\u2212': '-', '\u2022': '-', '\u25cf': '-', '\u25aa': '-',
    '\u2018': "'", '\u2019': "'", '\u201c': '"', '\u201d': '"', '\u2026': '...', '\u2265': '>=', '\u2264': '<=',
    '\u2192': '->', '\u2190': '<-', '\u00a0': ' ', '\u2009': ' ', '\u200b': '', '\u2713': 'v', '\u2714': 'v',
    '\u00b2': '2', '\u00b3': '3', '\u2103': 'C',
}


def clean(text):
    s = ''.join(_REPLACE.get(ch, ch) for ch in str(text or ''))
    return s.encode('latin-1', 'replace').decode('latin-1')


class _Doc(FPDF):
    def __init__(self, course_title):
        super().__init__(format='A4')
        self.course_title = clean(course_title)
        self.set_margins(20, 22, 20)
        self.set_auto_page_break(True, margin=22)
        self.set_title(self.course_title)
        self.set_creator('TERA')

    def header(self):
        self.set_fill_color(*NAVY)
        self.rect(0, 0, self.w, 12, 'F')
        self.set_xy(20, 3.5)
        self.set_font('Helvetica', 'B', 9)
        self.set_text_color(255, 255, 255)
        self.cell(40, 5, 'TERA')
        self.set_font('Helvetica', '', 8.5)
        self.cell(0, 5, self.course_title[:90], align='R')
        self.set_y(22)

    def footer(self):
        self.set_y(-14)
        self.set_font('Helvetica', '', 7.5)
        self.set_text_color(*MUTED)
        self.cell(0, 5, clean('Materi pembelajaran TERA. Ikuti SOP resmi lokasi dan arahan atasan untuk pekerjaan nyata.'))
        self.cell(0, 5, f'Hal. {self.page_no()}/{{nb}}', align='R')


def _body(pdf, text):
    for para in re.split(r'\n\s*\n', clean(text).strip()):
        lines = [l.rstrip() for l in para.split('\n') if l.strip()]
        if not lines:
            continue
        for line in lines:
            m = re.match(r'^\s*(?:[-*]|(\d+)[.)])\s+(.*)$', line)
            pdf.set_font('Helvetica', '', 11)
            pdf.set_text_color(30, 41, 59)
            if m:
                bullet = (m.group(1) + '.') if m.group(1) else '-'
                pdf.set_x(pdf.l_margin + 4)
                pdf.cell(7, 6.2, bullet)
                pdf.multi_cell(0, 6.2, m.group(2), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            else:
                pdf.multi_cell(0, 6.2, line, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)


def _lesson(pdf, course, lesson, index, total, competency_codes):
    pdf.add_page()
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_text_color(*PRIMARY)
    pdf.cell(0, 6, f'MODUL {index} DARI {total}', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font('Helvetica', 'B', 19)
    pdf.set_text_color(*NAVY)
    pdf.multi_cell(0, 9, clean(lesson.get('title')), align='L', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1)
    meta = [f'Kategori: {course.category}', f'Kompetensi: {", ".join(competency_codes)}' if competency_codes else '']
    pdf.set_font('Helvetica', '', 9)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 5, clean('   |   '.join(m for m in meta if m)), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_draw_color(226, 232, 240)
    pdf.line(pdf.l_margin, pdf.get_y() + 3, pdf.w - pdf.r_margin, pdf.get_y() + 3)
    pdf.ln(8)
    if lesson.get('body'):
        _body(pdf, lesson['body'])
    if lesson.get('url'):
        pdf.ln(2)
        pdf.set_font('Helvetica', 'B', 10)
        pdf.set_text_color(*NAVY)
        pdf.cell(0, 6, 'Sumber / video pendukung:', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', 'U', 10)
        pdf.set_text_color(*PRIMARY)
        pdf.multi_cell(0, 6, clean(lesson['url']), link=lesson['url'], new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def render_course_pdf(course, lessons):
    """Return PDF bytes for the given lessons (one lesson per page section)."""
    pdf = _Doc(course.title)
    codes = list(course.competencies.values_list('code', flat=True))
    all_lessons = course.lessons or []
    if len(lessons) > 1:
        pdf.add_page()
        pdf.set_y(70)
        pdf.set_font('Helvetica', 'B', 10)
        pdf.set_text_color(*PRIMARY)
        pdf.cell(0, 6, 'MATERI PEMBELAJARAN', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', 'B', 26)
        pdf.set_text_color(*NAVY)
        pdf.multi_cell(0, 12, clean(course.title), align='L', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(4)
        if course.description:
            pdf.set_font('Helvetica', '', 11.5)
            pdf.set_text_color(51, 65, 85)
            pdf.multi_cell(0, 6.5, clean(course.description), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(6)
        pdf.set_font('Helvetica', 'B', 11)
        pdf.set_text_color(*NAVY)
        pdf.cell(0, 7, 'Daftar modul', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font('Helvetica', '', 11)
        for i, l in enumerate(lessons, 1):
            pdf.cell(0, 6.5, clean(f'{i}.  {l.get("title", "")}'), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(6)
        pdf.set_font('Helvetica', '', 9)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 5, clean(f'Durasi {course.duration_minutes} menit  |  Dicetak {timezone.localdate():%d-%m-%Y}'))
    for l in lessons:
        index = next((i for i, x in enumerate(all_lessons, 1) if str(x.get('id')) == str(l.get('id'))), 1)
        _lesson(pdf, course, l, index, len(all_lessons), codes)
    return bytes(pdf.output())
