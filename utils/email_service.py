import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication

def send_email_notification(report_data, pdf_path=None):
    """
    Sends an automated diagnostic email alert & PDF report to patient or doctor.
    Supports Gmail SMTP (via App Password) or custom SMTP credentials.
    """
    recipient_email = report_data.get("patient_email")
    if not recipient_email or "@" not in recipient_email:
        print("Email Dispatch Notice: No valid patient email address provided.")
        return {
            "sent": False,
            "message": "No valid patient email address provided."
        }

    gmail_user = os.environ.get("GMAIL_USER", os.environ.get("SMTP_USER", ""))
    gmail_password = os.environ.get("GMAIL_APP_PASSWORD", os.environ.get("SMTP_PASSWORD", ""))

    patient_name = report_data.get("patient_name", "Patient")
    cancer_type = str(report_data.get("cancer_type", "Scan")).upper()
    label = report_data.get("label", "Diagnostic Scan")
    confidence_pct = report_data.get("confidence_pct", 0)
    risk = report_data.get("risk", "Low")
    stage = report_data.get("stage", "Stage 0")
    next_visit = report_data.get("next_visit_date", "N/A")
    last_visit = report_data.get("last_visit_date", "N/A")
    report_id = report_data.get("report_id", "N/A")

    is_emergency = (risk == "High")

    subject = f"[{'EMERGENCY ALERT - ' if is_emergency else ''}MediScan AI Report] {cancer_type} Analysis Results for {patient_name}"

    # Build HTML Content
    risk_color = "#dc2626" if risk == "High" else "#d97706" if risk == "Moderate" else "#16a34a"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body {{ font-family: Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 20px; color: #1e293b; }}
        .card {{ max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 12px; padding: 28px; border: 1px solid #e2e8f0; box-shadow: 0 4px 12px rgba(0,0,0,0.05); }}
        .header {{ border-bottom: 2px solid #2563eb; padding-bottom: 12px; margin-bottom: 20px; }}
        .brand {{ color: #2563eb; font-size: 24px; font-weight: bold; margin: 0; }}
        .alert-badge {{ background-color: #fef2f2; border: 1px solid #fca5a5; color: #991b1b; padding: 12px; border-radius: 8px; font-weight: bold; margin-bottom: 20px; }}
        .info-grid {{ width: 100%; border-collapse: collapse; margin-bottom: 20px; }}
        .info-grid td {{ padding: 8px 12px; border-bottom: 1px solid #f1f5f9; }}
        .info-label {{ font-weight: bold; color: #64748b; width: 40%; }}
        .badge-risk {{ color: {risk_color}; font-weight: bold; }}
        .footer {{ font-size: 11px; color: #94a3b8; margin-top: 24px; text-align: center; border-top: 1px solid #e2e8f0; padding-top: 12px; }}
      </style>
    </head>
    <body>
      <div class="card">
        <div class="header">
          <h2 class="brand">MediScan AI</h2>
          <p style="margin: 4px 0 0 0; color: #64748b; font-size: 13px;">Advanced Cancer Diagnostic & Appointment Portal</p>
        </div>

        {"<div class='alert-badge'>⚠️ EMERGENCY CLINICAL ALERT: High Risk Scan Detected. Please contact your physician immediately.</div>" if is_emergency else ""}

        <p>Dear <b>{patient_name}</b>,</p>
        <p>Your recent diagnostic scan analysis has been completed by MediScan AI. Below is the summary of your scan results and upcoming appointment schedule:</p>

        <table class="info-grid">
          <tr>
            <td class="info-label">Patient Name:</td>
            <td><b>{patient_name}</b> (ID: {report_data.get('patient_id', 'N/A')})</td>
          </tr>
          <tr>
            <td class="info-label">Target Scan Area:</td>
            <td>{cancer_type}</td>
          </tr>
          <tr>
            <td class="info-label">Model Classification:</td>
            <td><b>{label}</b></td>
          </tr>
          <tr>
            <td class="info-label">Confidence:</td>
            <td>{confidence_pct}%</td>
          </tr>
          <tr>
            <td class="info-label">Risk Level:</td>
            <td class="badge-risk">{risk.upper()} RISK</td>
          </tr>
          <tr>
            <td class="info-label">Estimated Stage:</td>
            <td>{stage}</td>
          </tr>
          <tr>
            <td class="info-label">Last Visit Date:</td>
            <td>{last_visit}</td>
          </tr>
          <tr>
            <td class="info-label">Next Visit Appointment:</td>
            <td><b style="color: #2563eb;">{next_visit}</b></td>
          </tr>
        </table>

        <div style="background-color: #f1f5f9; padding: 12px; border-radius: 8px; margin-bottom: 20px;">
          <h4 style="margin: 0 0 6px 0; color: #0f172a;">Clinical Summary:</h4>
          <p style="margin: 0; font-size: 13px; color: #334155;">{report_data.get('explanation', '')}</p>
        </div>

        <p style="font-size: 13px; color: #475569;">A full PDF copy of your diagnostic report has been attached to this email for your records and specialist consultations.</p>

        <div class="footer">
          <p>MediScan AI Diagnostic System | Report ID: {report_id}</p>
          <p>Confidential Medical Communication — Meant for authorized patient/clinician use only.</p>
        </div>
      </div>
    </body>
    </html>
    """

    if not gmail_user or not gmail_password:
        print(f"Gmail Dispatch Notice: Email credentials (GMAIL_USER / GMAIL_APP_PASSWORD) not set in environment. Simulated email prepared for {recipient_email}.")
        return {
            "sent": False,
            "simulated": True,
            "recipient": recipient_email,
            "message": "Email credentials not configured in environment. Report generated & saved locally."
        }

    try:
        msg = MIMEMultipart("mixed")
        msg["Subject"] = subject
        msg["From"] = f"MediScan AI <{gmail_user}>"
        msg["To"] = recipient_email

        html_part = MIMEText(html_content, "html", "utf-8")
        msg.attach(html_part)

        # Attach PDF if available
        if pdf_path and os.path.exists(pdf_path):
            with open(pdf_path, "rb") as f:
                pdf_attachment = MIMEApplication(f.read(), _subtype="pdf")
                pdf_attachment.add_header("Content-Disposition", "attachment", filename=os.path.basename(pdf_path))
                msg.attach(pdf_attachment)

        server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, [recipient_email], msg.as_string())
        server.close()

        print(f"Email successfully sent to {recipient_email}")
        return {
            "sent": True,
            "recipient": recipient_email,
            "message": f"Email successfully dispatched to {recipient_email}"
        }

    except Exception as e:
        print(f"Email dispatch error: {e}")
        return {
            "sent": False,
            "recipient": recipient_email,
            "error": str(e),
            "message": f"Email error: {str(e)}"
        }
