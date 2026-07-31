import os
import time
from datetime import datetime
from utils.translator import get_translation

def get_pdf_font_names(lang_code="en"):
    """
    Dynamically registers and returns the best TrueType Unicode font for the target language.
    Prevents hollow boxes by selecting fonts with full glyph coverage (ARIALUNI, Gautami, Segoe UI).
    """
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        font_dir = "C:/Windows/Fonts"
        arial_unicode = os.path.join(font_dir, "ARIALUNI.TTF")
        gautami_reg = os.path.join(font_dir, "gautami.ttf")
        gautami_bold = os.path.join(font_dir, "gautamib.ttf")
        segoe_reg = os.path.join(font_dir, "segoeui.ttf")
        segoe_bold = os.path.join(font_dir, "segoeuib.ttf")
        arial_reg = os.path.join(font_dir, "arial.ttf")
        arial_bold = os.path.join(font_dir, "arialbd.ttf")

        # 1. Primary Choice: ARIALUNI.TTF (Universal Unicode Font covering all Asian/European languages)
        if os.path.exists(arial_unicode):
            font_key = "ArialUnicodeMS"
            if font_key not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(font_key, arial_unicode))
            return font_key, font_key

        # 2. Telugu Specific Font (Gautami)
        if lang_code == "te" and os.path.exists(gautami_reg):
            reg_key = "GautamiReg"
            bold_key = "GautamiBold" if os.path.exists(gautami_bold) else "GautamiReg"
            if reg_key not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(reg_key, gautami_reg))
            if bold_key != reg_key and bold_key not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(bold_key, gautami_bold))
            return reg_key, bold_key

        # 3. Segoe UI for general Windows rendering
        if os.path.exists(segoe_reg) and os.path.exists(segoe_bold):
            reg_key, bold_key = "SegoeUI", "SegoeUIBold"
            if reg_key not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(reg_key, segoe_reg))
            if bold_key not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(bold_key, segoe_bold))
            return reg_key, bold_key

        if os.path.exists(arial_reg) and os.path.exists(arial_bold):
            reg_key, bold_key = "ArialWin", "ArialWinBold"
            if reg_key not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(reg_key, arial_reg))
            if bold_key not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(bold_key, arial_bold))
            return reg_key, bold_key

    except Exception as e:
        print(f"TTF Font Registration Exception: {e}")

    return 'Helvetica', 'Helvetica-Bold'


def generate_pdf_report(report_data, output_folder="static/reports_pdf", language="en"):
    """
    Generates a professional multi-language PDF diagnostic report for MediScan AI.
    Supports English, Spanish, French, German, Hindi, Telugu, Tamil, and Arabic.
    Returns the filepath of the generated PDF file.
    """
    os.makedirs(output_folder, exist_ok=True)
    report_id = report_data.get("report_id", "report")
    lang_code = (language or report_data.get("language") or "en").lower().strip()
    pdf_filename = f"MediScan_Report_{report_id[:8]}_{lang_code}.pdf"
    pdf_path = os.path.join(output_folder, pdf_filename)

    tr = get_translation(lang_code)
    font_regular, font_bold = get_pdf_font_names(lang_code)

    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage, HRFlowable
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch

        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )
        story = []
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            'DocTitle',
            parent=styles['Heading1'],
            fontName=font_bold,
            fontSize=16,
            leading=20,
            textColor=colors.HexColor('#0f172a')
        )
        subtitle_style = ParagraphStyle(
            'DocSubTitle',
            parent=styles['Normal'],
            fontName=font_regular,
            fontSize=9.5,
            leading=12,
            textColor=colors.HexColor('#64748b')
        )
        h2_style = ParagraphStyle(
            'SectionH2',
            parent=styles['Heading2'],
            fontName=font_bold,
            fontSize=11,
            leading=14,
            textColor=colors.HexColor('#1e293b'),
            spaceBefore=10,
            spaceAfter=6
        )
        body_style = ParagraphStyle(
            'BodyDark',
            parent=styles['Normal'],
            fontName=font_regular,
            fontSize=9,
            leading=12.5,
            textColor=colors.HexColor('#334155')
        )
        alert_style = ParagraphStyle(
            'AlertText',
            parent=styles['Normal'],
            fontName=font_bold,
            fontSize=9,
            leading=12.5,
            textColor=colors.HexColor('#991b1b')
        )

        # Header Title
        story.append(Paragraph(tr["title"], title_style))
        story.append(Paragraph(tr["subtitle"], subtitle_style))
        story.append(Spacer(1, 10))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#2563eb'), spaceBefore=2, spaceAfter=12))

        # Patient Info Table
        timestamp_ms = report_data.get("timestamp", int(time.time() * 1000))
        formatted_date = datetime.fromtimestamp(timestamp_ms / 1000.0).strftime('%B %d, %Y - %I:%M %p')

        patient_info_data = [
            [
                Paragraph(f"<b>{tr['patient_name']}:</b> " + str(report_data.get("patient_name", "N/A")), body_style),
                Paragraph(f"<b>{tr['patient_id']}:</b> " + str(report_data.get("patient_id", "N/A")), body_style)
            ],
            [
                Paragraph(f"<b>{tr['age_gender']}:</b> " + f"{report_data.get('patient_age', 'N/A')} / {report_data.get('patient_gender', 'N/A')}", body_style),
                Paragraph(f"<b>{tr['patient_email']}:</b> " + str(report_data.get("patient_email", "N/A")), body_style)
            ],
            [
                Paragraph(f"<b>{tr['last_visit']}:</b> " + str(report_data.get("last_visit_date", "N/A")), body_style),
                Paragraph(f"<b>{tr['next_visit']}:</b> <font color='#2563eb'><b>" + str(report_data.get("next_visit_date", "N/A")) + "</b></font>", body_style)
            ],
            [
                Paragraph(f"<b>{tr['report_id']}:</b> " + report_id, body_style),
                Paragraph(f"<b>{tr['generated_on']}:</b> " + formatted_date, body_style)
            ]
        ]
        info_table = Table(patient_info_data, colWidths=[3.6 * inch, 3.6 * inch])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(info_table)
        story.append(Spacer(1, 12))

        # Diagnostic Findings Header
        story.append(Paragraph(tr["findings_header"], h2_style))
        
        risk = str(report_data.get("risk", "Low"))
        risk_color = "#dc2626" if risk == "High" else "#d97706" if risk == "Moderate" else "#16a34a"
        risk_text_translated = tr.get("risk_high" if risk == "High" else ("risk_moderate" if risk == "Moderate" else "risk_low"), f"{risk.upper()} RISK")

        findings_data = [
            [
                Paragraph(f"<b>{tr['scan_type']}:</b>", body_style),
                Paragraph(str(report_data.get("cancer_type", "N/A")).upper(), body_style)
            ],
            [
                Paragraph(f"<b>{tr['classification']}:</b>", body_style),
                Paragraph(f"<b>{report_data.get('label', 'N/A')}</b>", body_style)
            ],
            [
                Paragraph(f"<b>{tr['confidence']}:</b>", body_style),
                Paragraph(f"<b>{report_data.get('confidence_pct', 0)}%</b>", body_style)
            ],
            [
                Paragraph(f"<b>{tr['risk_level']}:</b>", body_style),
                Paragraph(f"<font color='{risk_color}'><b>{risk_text_translated}</b></font>", body_style)
            ],
            [
                Paragraph(f"<b>{tr['stage_severity']}:</b>", body_style),
                Paragraph(f"{report_data.get('stage', 'Stage 0')} (Severity Score: {report_data.get('severity_score', 0)}/100)", body_style)
            ]
        ]

        findings_table = Table(findings_data, colWidths=[2.8 * inch, 4.4 * inch])
        findings_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#ffffff')),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#f1f5f9')),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(findings_table)
        story.append(Spacer(1, 12))

        # High Risk Alert Box if High Risk
        if risk == "High":
            alert_box_data = [[
                Paragraph(tr["high_risk_alert"], alert_style)
            ]]
            alert_table = Table(alert_box_data, colWidths=[7.2 * inch])
            alert_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fef2f2')),
                ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#fca5a5')),
                ('PADDING', (0, 0), (-1, -1), 8),
            ]))
            story.append(alert_table)
            story.append(Spacer(1, 12))

        # Explanation Section
        story.append(Paragraph(tr["explanation_header"], h2_style))
        story.append(Paragraph(str(report_data.get("explanation", "No detailed summary available.")), body_style))
        story.append(Spacer(1, 12))

        # Image if available
        image_path = report_data.get("image_path")
        if image_path and os.path.exists(image_path):
            try:
                story.append(Paragraph(tr["scan_attachment"], h2_style))
                rl_img = RLImage(image_path, width=2.5*inch, height=2.5*inch)
                story.append(rl_img)
                story.append(Spacer(1, 12))
            except Exception:
                pass

        # Footer & Disclaimer
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor('#cbd5e1'), spaceBefore=10, spaceAfter=8))
        story.append(Paragraph(tr["disclaimer"], subtitle_style))

        doc.build(story)
        print(f"PDF Diagnostic Report [{lang_code}] successfully generated at {pdf_path}")
        return pdf_path

    except Exception as e:
        print(f"ReportLab PDF generation error: {e}. Writing standard HTML/Text report fallback.")
        with open(pdf_path, "w", encoding="utf-8") as f:
            f.write(f"MediScan AI Diagnostic Report [{lang_code}]\nReport ID: {report_id}\nPatient: {report_data.get('patient_name')}\nResult: {report_data.get('label')}\nRisk: {report_data.get('risk')}\nNext Visit: {report_data.get('next_visit_date')}")
        return pdf_path
