"""PDF report generator for coastal management guidelines (lineamientos)."""

from datetime import datetime
from io import BytesIO
import os
import re
from xml.sax.saxutils import escape

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#1a3a5c")
BLUE = colors.HexColor("#204065")
ACCENT = colors.HexColor("#00a9e0")
SLATE_BG = colors.HexColor("#f8fafc")
SLATE_BORDER = colors.HexColor("#cbd5e1")
TEXT_DARK = colors.HexColor("#1e293b")
TEXT_MUTED = colors.HexColor("#64748b")


def _register_fonts():
    """Register Unicode TrueType fonts if available, otherwise fall back to Helvetica."""
    candidates = [
        (
            "DejaVuSans",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ),
        (
            "LiberationSans",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ),
    ]
    for family, regular_path, bold_path in candidates:
        if os.path.exists(regular_path):
            if family not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(family, regular_path))
            bold_name = f"{family}-Bold"
            if os.path.exists(bold_path):
                if bold_name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(bold_name, bold_path))
            else:
                bold_name = family
            return family, bold_name
    return "Helvetica", "Helvetica-Bold"


def _split_lineamiento_blocks(text):
    """Split lineamiento content into clean paragraph/item blocks."""
    if not text or text.strip().lower() in ("no disponible", "sin lineamiento", ""):
        return []

    blocks = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # Split inline numbered items if multiple appear on the same line
        parts = re.split(r"(?=(?:^|\s)\d+\.\s+)", line)
        for part in parts:
            cleaned = part.strip()
            if cleaned:
                blocks.append(cleaned)
    return blocks


def _find_logo_path():
    """Return path to the CEGAM/viewer logo if present on disk."""
    for rel_path in (
        os.path.join("static", "img", "LOGO1.jpeg"),
        os.path.join("static", "img", "logo_cegam_hoja.png"),
    ):
        full_path = os.path.join(settings.BASE_DIR, rel_path)
        if os.path.exists(full_path):
            return full_path
    return None


def build_lineamientos_pdf(report_data):
    """Generate a PDF byte buffer containing metadata and lineamientos sections."""
    font_regular, font_bold = _register_fonts()
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.4 * cm,
        bottomMargin=1.8 * cm,
        title=f"Reporte de Lineamientos - {report_data['nombre']}",
        author="CEGAM - Visor Geográfico Costero de Quintana Roo",
    )

    base_styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=base_styles["Title"],
        fontName=font_bold,
        fontSize=15,
        leading=19,
        textColor=NAVY,
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        fontName=font_regular,
        fontSize=10,
        leading=14,
        textColor=TEXT_MUTED,
        alignment=TA_LEFT,
        spaceAfter=10,
    )
    meta_label_style = ParagraphStyle(
        "MetaLabel",
        fontName=font_bold,
        fontSize=8.5,
        leading=11,
        textColor=NAVY,
    )
    meta_val_style = ParagraphStyle(
        "MetaValue",
        fontName=font_regular,
        fontSize=8.5,
        leading=11,
        textColor=TEXT_DARK,
    )
    section_header_style = ParagraphStyle(
        "SectionHeader",
        fontName=font_bold,
        fontSize=10,
        leading=13,
        textColor=colors.white,
        alignment=TA_LEFT,
    )
    item_style = ParagraphStyle(
        "LineamientoItem",
        fontName=font_regular,
        fontSize=9,
        leading=13.5,
        textColor=TEXT_DARK,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
    )
    subheading_style = ParagraphStyle(
        "LineamientoSubheading",
        fontName=font_bold,
        fontSize=9,
        leading=13,
        textColor=BLUE,
        alignment=TA_LEFT,
        spaceBefore=4,
        spaceAfter=5,
        keepWithNext=True,
    )
    empty_style = ParagraphStyle(
        "EmptyItem",
        fontName=font_regular,
        fontSize=9,
        leading=12,
        textColor=TEXT_MUTED,
        spaceAfter=6,
    )

    logo_path = _find_logo_path()
    generated_at = datetime.now().strftime("%d/%m/%Y %H:%M")

    def draw_header_footer(canvas, pdf_doc):
        canvas.saveState()
        page_w, page_h = letter

        # Header background strip
        header_h = 1.45 * cm
        canvas.setFillColor(NAVY)
        canvas.rect(0, page_h - header_h, page_w, header_h, stroke=0, fill=1)
        canvas.setFillColor(ACCENT)
        canvas.rect(0, page_h - header_h - 2, page_w, 2, stroke=0, fill=1)

        text_x = pdf_doc.leftMargin
        if logo_path:
            try:
                canvas.drawImage(
                    logo_path,
                    pdf_doc.leftMargin,
                    page_h - header_h + 0.22 * cm,
                    width=1.0 * cm,
                    height=1.0 * cm,
                    preserveAspectRatio=True,
                    mask="auto",
                )
                text_x += 1.25 * cm
            except Exception:
                pass

        canvas.setFillColor(colors.white)
        canvas.setFont(font_bold, 9.5)
        canvas.drawString(
            text_x,
            page_h - 0.68 * cm,
            "Lineamientos de gestión para la zona costera - Estado de Quintana Roo",
        )
        canvas.setFont(font_regular, 7.8)
        canvas.setFillColor(colors.HexColor("#cbd5e1"))
        canvas.drawString(
            text_x,
            page_h - 1.12 * cm,
            f"Reporte de Lineamientos · {report_data['nivel_label']} · {report_data['codigo']}",
        )

        # Footer
        canvas.setStrokeColor(SLATE_BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(pdf_doc.leftMargin, 1.3 * cm, page_w - pdf_doc.rightMargin, 1.3 * cm)

        canvas.setFillColor(TEXT_MUTED)
        canvas.setFont(font_regular, 7.5)
        canvas.drawString(
            pdf_doc.leftMargin,
            0.9 * cm,
            f"Generado el {generated_at} · Visor Geográfico Costero CEGAM",
        )
        canvas.drawRightString(
            page_w - pdf_doc.rightMargin,
            0.9 * cm,
            f"Página {pdf_doc.page}",
        )
        canvas.restoreState()

    story = []
    story.append(
        Paragraph(
            escape(f"Reporte de Lineamientos: {report_data['nombre']}"),
            title_style,
        )
    )
    story.append(
        Paragraph(
            escape(f"{report_data['nivel_label']} · Código: {report_data['codigo']}"),
            subtitle_style,
        )
    )

    usable_w = letter[0] - 3.6 * cm

    def build_section_banner(title_text):
        banner = Table(
            [[Paragraph(escape(title_text.upper()), section_header_style)]],
            colWidths=[usable_w],
        )
        banner.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), BLUE),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        banner.keepWithNext = True
        return banner

    def build_kv_table(pairs):
        rows = []
        for label, value in pairs:
            val_str = str(value).strip() if value not in (None, "") else "No disponible"
            rows.append(
                [
                    Paragraph(escape(str(label)), meta_label_style),
                    Paragraph(escape(val_str), meta_val_style),
                ]
            )
        if not rows:
            return None
        table = Table(rows, colWidths=[usable_w * 0.36, usable_w * 0.64])
        style_cmds = [
            ("BOX", (0, 0), (-1, -1), 0.6, SLATE_BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, SLATE_BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        for idx in range(len(rows)):
            bg = SLATE_BG if idx % 2 == 0 else colors.white
            style_cmds.append(("BACKGROUND", (0, idx), (-1, idx), bg))
        table.setStyle(TableStyle(style_cmds))
        return table

    # Niveles de análisis
    meta_table = build_kv_table(report_data.get("metadata", []))
    if meta_table:
        story.append(build_section_banner("Niveles de análisis"))
        story.append(Spacer(1, 4))
        story.append(meta_table)
        story.append(Spacer(1, 12))

    # Datos generales
    datos_table = build_kv_table(report_data.get("datos_generales", []))
    if datos_table:
        story.append(build_section_banner("Datos Generales"))
        story.append(Spacer(1, 4))
        story.append(datos_table)
        story.append(Spacer(1, 14))

    for sec_title, sec_content in report_data.get("sections", []):
        story.append(build_section_banner(sec_title))
        story.append(Spacer(1, 6))

        blocks = _split_lineamiento_blocks(sec_content)
        if not blocks:
            story.append(Paragraph("No disponible", empty_style))
        else:
            for block in blocks:
                escaped = escape(block)
                if block.startswith("—") and block.endswith("—"):
                    story.append(Paragraph(escaped, subheading_style))
                else:
                    match = re.match(r"^(\d+\.)\s+(.*)$", block)
                    if match:
                        num_prefix = escape(match.group(1))
                        body_text = escape(match.group(2))
                        story.append(
                            Paragraph(f"<b>{num_prefix}</b> {body_text}", item_style)
                        )
                    else:
                        story.append(Paragraph(escaped, item_style))

        story.append(Spacer(1, 10))

    doc.build(story, onFirstPage=draw_header_footer, onLaterPages=draw_header_footer)
    buffer.seek(0)
    return buffer
