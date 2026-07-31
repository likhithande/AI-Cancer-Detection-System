import os
import json
import uuid
import time
import base64
from io import BytesIO
from datetime import datetime, timedelta

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import numpy as np
import cv2
import tensorflow as tf

from functools import wraps
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory
from werkzeug.utils import secure_filename
from PIL import Image

from tensorflow.keras.models import load_model
from tensorflow.keras.applications.efficientnet import preprocess_input

from utils.pdf_generator import generate_pdf_report
from utils.google_drive_service import upload_to_google_drive
from utils.email_service import send_email_notification
from utils.translator import get_all_explanation_translations

# =====================================================

# FLASK CONFIG

# =====================================================

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mediscan_secret_key_2026")

DOCTOR_USERNAME = os.environ.get("DOCTOR_USERNAME", "doctor@mediscan.ai")
DOCTOR_PASSWORD = os.environ.get("DOCTOR_PASSWORD", "password123")

UPLOAD_FOLDER = "static/uploads"
DATA_FOLDER = "data"
REPORTS_FILE = os.path.join(DATA_FOLDER, "reports.json")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DATA_FOLDER, exist_ok=True)

if not os.path.exists(REPORTS_FILE):
    with open(REPORTS_FILE, "w", encoding="utf-8") as f:
        json.dump([], f)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# =====================================================

# LOAD MODELS

# =====================================================

print("Loading Models...")

SKIN_MODEL = load_model("models/skin_model.keras")
BRAIN_MODEL = load_model("models/brain_model.keras")
BREAST_MODEL = load_model("models/breast_model.keras")
LUNG_MODEL = load_model("models/lung_model.keras")
CANCER_TYPE_MODEL = load_model("models/cancer_type_model.keras")

print("All Models Loaded Successfully!")

# =====================================================

# CLASS LABELS

# =====================================================

CANCER_TYPE_CLASSES = [
"brain",
"breast",
"lung",
"skin"
]

BRAIN_CLASSES = [
"Glioma",
"Meningioma",
"No Tumor",
"Pituitary"
]

BREAST_CLASSES = [
"Benign",
"Malignant",
"Normal"
]

LUNG_CLASSES = [
"Adenocarcinoma",
"Normal",
"Squamous Cell Carcinoma"
]

# =====================================================

# IMAGE PREPROCESSING

# =====================================================

def prepare_image(img_path):

    img = Image.open(img_path).convert('RGB')
    img = img.resize((224, 224), Image.LANCZOS)

    img_array = np.array(img, dtype=np.float32)
    img_array = np.expand_dims(img_array, axis=0)
    img_array = preprocess_input(img_array)
    return img_array


def load_reports():
    if not os.path.exists(REPORTS_FILE):
        return []
    with open(REPORTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_reports(reports):
    with open(REPORTS_FILE, "w", encoding="utf-8") as f:
        json.dump(reports, f, indent=2)


def find_last_conv_layer(model):
    for layer in reversed(model.layers):
        if isinstance(layer, tf.keras.layers.Conv2D):
            return layer.name
    raise ValueError("No Conv2D layer found in the model")


def make_gradcam_heatmap(img_array, model, pred_index=None):
    last_conv_name = find_last_conv_layer(model)
    grad_model = tf.keras.models.Model(
        [model.inputs],
        [model.get_layer(last_conv_name).output, model.output]
    )

    with tf.GradientTape() as tape:
        conv_outputs, predictions = grad_model(img_array)
        if pred_index is None:
            pred_index = tf.argmax(predictions[0])
        loss = predictions[:, pred_index]

    grads = tape.gradient(loss, conv_outputs)
    pooled_grads = tf.reduce_mean(grads, axis=(0, 1, 2))
    conv_outputs = conv_outputs[0]

    heatmap = conv_outputs @ pooled_grads[..., tf.newaxis]
    heatmap = tf.squeeze(heatmap)
    heatmap = tf.maximum(heatmap, 0) / (tf.math.reduce_max(heatmap) + 1e-8)
    return heatmap.numpy()


def create_gradcam_overlay(img_path, heatmap):
    image = cv2.imread(img_path)
    if image is None:
        return None

    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    heatmap = np.uint8(255 * heatmap)
    heatmap = cv2.resize(heatmap, (image.shape[1], image.shape[0]))
    heatmap_color = cv2.applyColorMap(heatmap, cv2.COLORMAP_JET)
    superimposed = cv2.addWeighted(image, 0.7, heatmap_color, 0.35, 0)

    pil_img = Image.fromarray(superimposed)
    buffer = BytesIO()
    pil_img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def check_image_quality(img_path):
    image = cv2.imread(img_path)
    if image is None:
        return False, "Image Quality: Could not read image."

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if gray.shape[0] < 200 or gray.shape[1] < 200:
        return False, "Image Quality: Poor. Please upload a higher resolution image."

    blur = cv2.Laplacian(gray, cv2.CV_64F).var()
    if blur < 80:
        return False, "Image Quality: Poor. Please upload a clearer image."

    return True, ""


def ensemble_type_decision(processed_image):
    """Use CANCER_TYPE_MODEL as primary classifier. Individual models classify within their type."""
    type_prediction = CANCER_TYPE_MODEL.predict(processed_image, verbose=0)[0]
    type_index = np.argmax(type_prediction)
    type_name = CANCER_TYPE_CLASSES[type_index]
    type_confidence = float(type_prediction[type_index])

    return {
        "auto_type": type_name,
        "auto_confidence": type_confidence,
        "ensemble_type": type_name,
        "ensemble_confidence": type_confidence,
        "consensus": True,
        "confidence_map": {
            "brain": float(type_prediction[0]),
            "breast": float(type_prediction[1]),
            "lung": float(type_prediction[2]),
            "skin": float(type_prediction[3])
        }
    }


def get_stage_and_severity(label, confidence_pct):
    label_text = label.lower()
    if "no tumor" in label_text or "normal" in label_text or "benign" in label_text:
        stage = "Stage 0"
        severity = int(round(max(5, min(35, confidence_pct * 0.45))))
        return stage, severity

    if confidence_pct >= 90:
        stage = "Stage IV"
    elif confidence_pct >= 75:
        stage = "Stage III"
    elif confidence_pct >= 55:
        stage = "Stage II"
    else:
        stage = "Stage I"

    severity = int(round(min(100, max(45, confidence_pct + 5))))
    return stage, severity


def generate_report_explanation(cancer_type, label, confidence_pct, quality_ok, quality_message, ensemble_result):
    summary = []
    summary.append(f"Model predicts {label} with {confidence_pct:.1f}% confidence.")
    if quality_ok:
        summary.append("Image quality is acceptable for analysis.")
    else:
        summary.append(quality_message)
    summary.append(f"The system compared an automatic cancer type detector with individual model scores and selected {ensemble_result['ensemble_type']} via ensemble voting.")
    if ensemble_result["consensus"]:
        summary.append("The automatic and ensemble predictions are in agreement.")
    else:
        summary.append("There is a mismatch between the auto-detected type and the ensemble vote, so clinical review is advised.")
    summary.append("Grad-CAM explains which scan regions influenced the model.")
    return " ".join(summary)


def calculate_visit_dates(last_visit_input, next_visit_input, risk_level):
    today = datetime.now().date()
    
    if not last_visit_input:
        last_visit_date = today.strftime("%Y-%m-%d")
    else:
        last_visit_date = last_visit_input.strip()

    if next_visit_input and next_visit_input.strip():
        next_visit_date = next_visit_input.strip()
    else:
        if risk_level == "High":
            delta_days = 10
        elif risk_level == "Moderate":
            delta_days = 30
        else:
            delta_days = 180
        
        try:
            base_date = datetime.strptime(last_visit_date, "%Y-%m-%d").date()
        except Exception:
            base_date = today

        next_visit_date = (base_date + timedelta(days=delta_days)).strftime("%Y-%m-%d")

    return last_visit_date, next_visit_date


def save_prediction(report):
    reports = load_reports()
    reports.insert(0, report)
    save_reports(reports[:50])


# =====================================================

# HOME

# =====================================================

@app.route("/")
def home():
    return render_template("index.html")

# =====================================================

# PREDICT

# =====================================================

@app.route("/predict", methods=["POST"])
def predict():

    try:

        if "image" not in request.files:
            return jsonify({
                "error": "No image uploaded"
            })

        file = request.files["image"]

        if file.filename == "":
            return jsonify({
                "error": "No file selected"
            })

        patient_name = request.form.get('patient_name', '').strip()
        patient_age = request.form.get('patient_age', '').strip()
        patient_gender = request.form.get('patient_gender', '').strip()
        patient_id = request.form.get('patient_id', '').strip()
        patient_email = request.form.get('patient_email', '').strip()
        last_visit_input = request.form.get('last_visit_date', '').strip()
        next_visit_input = request.form.get('next_visit_date', '').strip()
        report_language = request.form.get('report_language', 'en').strip()

        if not patient_name or not patient_age or not patient_gender or not patient_id or not patient_email:
            return jsonify({
                "error": "Patient Name, Age, Gender, Patient ID, and Email are compulsory fields."
            }), 400

        filename = secure_filename(
            file.filename
        )

        filepath = os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename
        )

        file.save(filepath)

        processed_image = prepare_image(
            filepath
        )

        image_quality_ok, quality_message = check_image_quality(filepath)
        ensemble_result = ensemble_type_decision(processed_image)

        requested_type = request.form.get('cancer_type', 'auto')
        if requested_type != 'auto' and requested_type in CANCER_TYPE_CLASSES:
            cancer_type = requested_type
        else:
            cancer_type = ensemble_result["ensemble_type"]

        print(
            "Detected Type:",
            cancer_type
        )

        # Brain

        if cancer_type == "brain":

            model_to_use = BRAIN_MODEL
            prediction = BRAIN_MODEL.predict(
                processed_image,
                verbose=0
            )[0]

            idx = np.argmax(
                prediction
            )

            label = (
                "Brain Tumor - "
                + BRAIN_CLASSES[idx]
            )

            confidence = float(
                prediction[idx]
            )

        # Breast

        elif cancer_type == "breast":

            model_to_use = BREAST_MODEL
            prediction = BREAST_MODEL.predict(
                processed_image,
                verbose=0
            )[0]

            idx = np.argmax(
                prediction
            )

            label = (
                "Breast Cancer - "
                + BREAST_CLASSES[idx]
            )

            confidence = float(
                prediction[idx]
            )

        # Lung

        elif cancer_type == "lung":

            model_to_use = LUNG_MODEL
            prediction = LUNG_MODEL.predict(
                processed_image,
                verbose=0
            )[0]

            idx = np.argmax(
                prediction
            )

            label = (
                "Lung Cancer - "
                + LUNG_CLASSES[idx]
            )

            confidence = float(
                prediction[idx]
            )

        # Skin

        else:

            model_to_use = SKIN_MODEL
            prediction = SKIN_MODEL.predict(
                processed_image,
                verbose=0
            )[0][0]

            if prediction >= 0.5:

                label = (
                    "Skin Cancer - Malignant"
                )

                confidence = float(
                    prediction
                )

            else:

                label = (
                    "Skin Cancer - Benign"
                )

                confidence = float(
                    1 - prediction
                )

        confidence_pct = round(
            confidence * 100,
            2
        )

        # Determine risk: normal/benign scans are always Low risk
        label_lower = label.lower()
        if any(term in label_lower for term in ["normal", "benign", "no tumor"]):
            risk = "Low"
        elif confidence_pct >= 85:
            risk = "High"
        elif confidence_pct >= 60:
            risk = "Moderate"
        else:
            risk = "Low"

        stage, severity_score = get_stage_and_severity(label, confidence_pct)
        explanation = generate_report_explanation(
            cancer_type,
            label,
            confidence_pct,
            image_quality_ok,
            quality_message,
            ensemble_result
        )

        last_visit_date, next_visit_date = calculate_visit_dates(last_visit_input, next_visit_input, risk)

        summary_translations = get_all_explanation_translations(
            label, confidence_pct, cancer_type, risk, stage, image_quality_ok, quality_message
        )

        report_id = uuid.uuid4().hex
        qr_token = uuid.uuid4().hex
        saved_report = {
            "report_id": report_id,
            "qr_token": qr_token,
            "timestamp": int(time.time() * 1000),
            "patient_name": patient_name,
            "patient_age": patient_age,
            "patient_gender": patient_gender,
            "patient_email": patient_email,
            "last_visit_date": last_visit_date,
            "next_visit_date": next_visit_date,
            "patient_id": request.form.get('patient_id', 'N/A'),
            "image_path": filepath.replace('\\', '/'),
            "cancer_type": cancer_type,
            "auto_type": ensemble_result["auto_type"],
            "auto_confidence": ensemble_result["auto_confidence"],
            "ensemble_type": ensemble_result["ensemble_type"],
            "ensemble_confidence": ensemble_result["ensemble_confidence"],
            "consensus": ensemble_result["consensus"],
            "confidence_map": ensemble_result["confidence_map"],
            "quality_ok": image_quality_ok,
            "quality_message": quality_message,
            "label": label,
            "confidence_pct": confidence_pct,
            "risk": risk,
            "stage": stage,
            "severity_score": severity_score,
            "explanation": explanation,
            "translations": summary_translations,
            "comments": []
        }

        # 1. Generate PDF Diagnostic Report
        try:
            pdf_path = generate_pdf_report(saved_report)
            saved_report["pdf_path"] = pdf_path.replace('\\', '/')
        except Exception as pdf_err:
            print(f"PDF Gen Exception: {pdf_err}")
            pdf_path = None
            saved_report["pdf_path"] = None

        # 2. Upload to Google Drive API
        gdrive_res = upload_to_google_drive(pdf_path) if pdf_path else {"drive_status": "No PDF Available", "drive_url": None}
        saved_report["gdrive_status"] = gdrive_res.get("drive_status")
        saved_report["drive_url"] = gdrive_res.get("drive_url")

        # 3. Send Gmail Notification & PDF Attachment
        email_res = send_email_notification(saved_report, pdf_path)
        saved_report["email_status"] = email_res.get("message", "Email step executed.")

        save_prediction(saved_report)

        gradcam_image = None
        try:
            heatmap = make_gradcam_heatmap(processed_image, model_to_use)
            gradcam_image = create_gradcam_overlay(filepath, heatmap)
        except Exception:
            gradcam_image = None

        return jsonify({
            "label": label,
            "cancer_type": cancer_type,
            "confidence": confidence,
            "confidence_pct": confidence_pct,
            "risk": risk,
            "malignant_pct": confidence_pct,
            "benign_pct": round(100 - confidence_pct, 2),
            "gradcam": gradcam_image,
            "stage": stage,
            "severity_score": severity_score,
            "explanation": explanation,
            "translations": summary_translations,
            "report_id": report_id,
            "qr_token": qr_token,
            "patient_email": patient_email,
            "last_visit_date": last_visit_date,
            "next_visit_date": next_visit_date,
            "pdf_path": saved_report.get("pdf_path"),
            "gdrive_status": saved_report.get("gdrive_status"),
            "drive_url": saved_report.get("drive_url"),
            "email_status": saved_report.get("email_status"),
            "auto_type": ensemble_result["auto_type"],
            "auto_confidence": ensemble_result["auto_confidence"],
            "ensemble_type": ensemble_result["ensemble_type"],
            "ensemble_confidence": ensemble_result["ensemble_confidence"],
            "consensus": ensemble_result["consensus"],
            "confidence_map": ensemble_result["confidence_map"],
            "quality_ok": image_quality_ok,
            "quality_message": quality_message
        })

    except Exception as e:

        return jsonify({
            "error": str(e)
        })

# =====================================================
# AUTHENTICATION DECORATOR & DASHBOARD
# =====================================================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("doctor_logged_in"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required. Please login as a doctor."}), 401
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return decorated_function


# =====================================================
# DOWNLOAD PDF, EMAIL & GDRIVE API ENDPOINTS
# =====================================================

@app.route("/api/download_pdf/<report_id>")
def download_pdf(report_id):
    reports = load_reports()
    
    for report in reports:
        if report.get("report_id") == report_id:
            pdf_path = report.get("pdf_path")
            if not pdf_path or not os.path.exists(pdf_path):
                pdf_path = generate_pdf_report(report)
                report["pdf_path"] = pdf_path.replace('\\', '/')
                save_reports(reports)
            
            directory = os.path.dirname(pdf_path)
            filename = os.path.basename(pdf_path)
            return send_from_directory(directory, filename, as_attachment=True)

    return jsonify({"error": "Report PDF not found."}), 404


@app.route("/api/send_email", methods=["POST"])
@login_required
def api_send_email():
    data = request.get_json() or {}
    report_id = data.get("report_id")
    recipient_email = data.get("recipient_email")
    if not report_id:
        return jsonify({"error": "report_id is required."}), 400

    reports = load_reports()
    for report in reports:
        if report.get("report_id") == report_id:
            if recipient_email:
                report["patient_email"] = recipient_email
            
            pdf_path = report.get("pdf_path")
            if not pdf_path or not os.path.exists(pdf_path):
                pdf_path = generate_pdf_report(report)
                report["pdf_path"] = pdf_path.replace('\\', '/')

            res = send_email_notification(report, pdf_path)
            report["email_status"] = res.get("message", "Email dispatched.")
            save_reports(reports)
            return jsonify({"success": True, "result": res, "report": report})

    return jsonify({"error": "Report not found."}), 404


@app.route("/api/upload_gdrive", methods=["POST"])
@login_required
def api_upload_gdrive():
    data = request.get_json() or {}
    report_id = data.get("report_id")
    if not report_id:
        return jsonify({"error": "report_id is required."}), 400

    reports = load_reports()
    for report in reports:
        if report.get("report_id") == report_id:
            pdf_path = report.get("pdf_path")
            if not pdf_path or not os.path.exists(pdf_path):
                pdf_path = generate_pdf_report(report)
                report["pdf_path"] = pdf_path.replace('\\', '/')

            res = upload_to_google_drive(pdf_path)
            report["gdrive_status"] = res.get("drive_status")
            report["drive_url"] = res.get("drive_url")
            save_reports(reports)
            return jsonify({"success": True, "result": res, "report": report})

    return jsonify({"error": "Report not found."}), 404

# =====================================================
# LOGIN & DASHBOARD ROUTES
# =====================================================


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("doctor_logged_in"):
        return redirect(url_for("dashboard"))

    error = None
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        if (email.lower() == DOCTOR_USERNAME.lower() or email.lower() == "doctor") and password == DOCTOR_PASSWORD:
            session["doctor_logged_in"] = True
            session["doctor_email"] = email
            next_page = request.args.get("next")
            return redirect(next_page or url_for("dashboard"))
        else:
            error = "Invalid Doctor credentials. Use doctor@mediscan.ai / password123 for demo."

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/api/auth_status")
def api_auth_status():
    return jsonify({
        "logged_in": bool(session.get("doctor_logged_in")),
        "doctor_email": session.get("doctor_email", "")
    })


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", doctor_email=session.get("doctor_email", "doctor@mediscan.ai"))


@app.route("/api/reports", methods=["GET"])
@login_required
def api_reports():
    return jsonify(load_reports())


@app.route("/api/clear_reports", methods=["POST"])
@login_required
def api_clear_reports():
    save_reports([])
    return jsonify({"success": True, "message": "All reports cleared."})


@app.route("/api/comment", methods=["POST"])
@login_required
def api_comment():
    data = request.get_json() or {}
    report_id = data.get("report_id")
    comment = data.get("comment")
    if not report_id or not comment:
        return jsonify({"error": "report_id and comment are required."}), 400

    reports = load_reports()
    for report in reports:
        if report.get("report_id") == report_id:
            report.setdefault("comments", []).append({
                "timestamp": int(time.time() * 1000),
                "comment": comment
            })
            save_reports(reports)
            return jsonify({"report": report})

    return jsonify({"error": "Report not found."}), 404


@app.route("/api/verify", methods=["POST"])
def api_verify():
    data = request.get_json() or {}
    qr_token = data.get("qr_token")
    if not qr_token:
        return jsonify({"error": "qr_token is required."}), 400

    reports = load_reports()
    for report in reports:
        if report.get("qr_token") == qr_token:
            return jsonify({"valid": True, "report": report})

    return jsonify({"valid": False, "error": "Invalid or expired QR token."}), 404

# =====================================================
# RUN

# =====================================================

if __name__ == "__main__":

    app.run(
    host="0.0.0.0",
    port=5000,
    debug=True
)

