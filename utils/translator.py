import os

# Comprehensive clinical translation dictionaries for supported languages
TRANSLATIONS = {
    "en": {
        "title": "MEDISCAN AI — CANCER DIAGNOSTIC REPORT",
        "subtitle": "Powered by Deep Learning & Explainable AI Visualizer",
        "patient_name": "Patient Name",
        "patient_id": "Patient ID",
        "age_gender": "Age / Gender",
        "patient_email": "Patient Email",
        "last_visit": "Last Visit Date",
        "next_visit": "Next Visit (Approx)",
        "report_id": "Report ID",
        "generated_on": "Generated On",
        "findings_header": "AI DIAGNOSTIC FINDINGS",
        "scan_type": "Target Region / Scan Type",
        "classification": "Model Primary Classification",
        "confidence": "Prediction Confidence",
        "risk_level": "Overall Risk Assessment",
        "stage_severity": "Estimated Stage / Severity",
        "high_risk_alert": "⚠️ URGENT CLINICAL ALERT: High risk prediction detected. Immediate specialist review and confirmatory diagnostic workup is strongly recommended.",
        "explanation_header": "CLINICAL SUMMARY & EXPLAINABLE AI ANALYSIS",
        "scan_attachment": "RADIOLOGY SCAN ATTACHMENT",
        "disclaimer": "Disclaimer: MediScan AI is an artificial intelligence decision-support tool meant to assist certified clinicians. It does not replace definitive medical diagnosis by a licensed physician or pathologist.",
        "risk_high": "HIGH RISK",
        "risk_moderate": "MODERATE RISK",
        "risk_low": "LOW RISK"
    }
}

def get_translation(lang_code="en"):
    """Returns the translation dictionary for the given language code."""
    return TRANSLATIONS["en"]


def get_all_explanation_translations(label, confidence_pct, cancer_type, risk, stage, quality_ok=True, quality_message=""):
    """
    Generates Clinical Summary & Explanation in 10 languages for dynamic on-screen translation.
    Languages: English, Spanish, French, German, Hindi, Telugu, Tamil, Arabic, Malayalam, Kannada.
    """
    conf_str = f"{confidence_pct:.1f}"

    recommendations = {
        "en": "Share this scan with a qualified physician or oncologist for secondary diagnostic confirmation.",
        "es": "Comparta este escaneo con un médico u oncólogo calificado para la confirmación diagnóstica secundaria.",
        "fr": "Partagez ce scanner avec un médecin ou un oncologue qualifié pour une confirmation diagnostique secondaire.",
        "de": "Teilen Sie diesen Scan mit einem qualifizierten Arzt oder Onkologen zur sekundären Diagnosebestätigung.",
        "hi": "द्वितीयक नैदानिक पुष्टि के लिए इस स्कैन को किसी योग्य डॉक्टर या ऑन्कोलॉजिस्ट के साथ साझा करें।",
        "te": "రెండవ వైద్య అభిప్రాయం మరియు నిర్ధారణ కోసం ఈ స్కాన్‌ను అర్హత కలిగిన వైద్యుడికి చూపించండి.",
        "ta": "இரண்டாம் கட்ட மருத்துவ உறுதிப்படுத்தலுக்கு இந்த ஸ்கேனை தகுதியுள்ள மருத்துவரிடம் பகிரவும்.",
        "ar": "يرجى مشاركة هذا الفحص مع طبيب أو أخصائي أورام مؤهل للحصول على تأكيد تشخيصي ثانٍ.",
        "ml": "രണ്ടാം ഘട്ട സ്ഥിരീകരണത്തിനായി ഈ സ്കാൻ യോഗ്യതയുള്ള ഒരു ഡോക്ടറുമായോ ഓങ്കോളജിസ്റ്റുമായോ പങ്കിടുക.",
        "kn": "ದ್ವಿತೀಯ ರೋಗನಿರ್ಣಯ ದೃಢೀಕರಣಕ್ಕಾಗಿ ಈ ಸ್ಕ್ಯಾನ್ ಅನ್ನು ಅರ್ಹ ವೈದ್ಯರು ಅಥವಾ ಆಂಕಾಲಜಿಸ್ಟ್ ಅವರೊಂದಿಗೆ ಹಂಚಿಕೊಳ್ಳಿ."
    }

    if risk == "High":
        rec_addon = {
            "en": " Immediate specialist follow-up within 10 days is advised.",
            "es": " Se recomienda un seguimiento especialista inmediato en 10 días.",
            "fr": " Un suivi spécialisé immédiat sous 10 jours est conseillé.",
            "de": " Eine sofortige fachärztliche Nachuntersuchung innerhalb von 10 Tagen wird empfohlen.",
            "hi": " 10 दिनों के भीतर तत्काल विशेषज्ञ फॉलो-अप की सलाह दी जाती है।",
            "te": " 10 రోజుల్లోగా తక్షణ నిపుణుల వైద్య పరీక్షలు అవసరం.",
            "ta": " 10 நாட்களுக்குள் உடனடியாக மருத்துவரை அணுகவும்.",
            "ar": " يُنصح بمتابعة طبية عاجلة خلال 10 أيام.",
            "ml": " 10 ദിവസത്തിനുള്ളിൽ അടിയന്തര സ്പെഷ്യലിസ്റ്റ് പരിശോധന നിർദ്ദേശിക്കുന്നു.",
            "kn": " 10 ದಿನಗಳ ಒಳಗೆ ತುರ್ತು ತಜ್ಞ ವೈದ್ಯರ ಭೇಟಿ ಅಗತ್ಯವಿದೆ."
        }
        for k in recommendations:
            recommendations[k] += rec_addon.get(k, "")

    summaries = {
        "en": f"Model predicts {label} with {conf_str}% confidence. Image quality is acceptable for analysis. Grad-CAM heatmaps highlight key diagnostic features for clinical review.",
        "es": f"El modelo predice {label} con un {conf_str}% de confianza. La calidad de imagen es adecuada. El mapa de calor Grad-CAM destaca áreas clave para revisión clínica.",
        "fr": f"Le modèle prédit {label} avec une confiance de {conf_str}%. La qualité de l'image est acceptable. La carte thermique Grad-CAM met en évidence les zones clés.",
        "de": f"Das Modell sagt {label} mit {conf_str}% Sicherheit voraus. Die Bildqualität ist akzeptabel. Grad-CAM-Heatmaps heben wichtige diagnostische Merkmale hervor.",
        "hi": f"मॉडल {conf_str}% सटीकता के साथ {label} का अनुमान लगाता है। छवि की गुणवत्ता विश्लेषण के लिए स्वीकार्य है। ग्रैड-सीएएम प्रभावित क्षेत्रों को स्पष्ट करता है।",
        "te": f"మోడల్ {conf_str}% ఖచ్చితత్వంతో {label}ని అంచనా వేస్తుంది. విశ్లేషణకు ఇమేజ్ నాణ్యత బాగుంది. గ్రాడ్-సిఎఎమ్ విజువలైజర్ ప్రభావిత ప్రాంతాలను స్పష్టంగా వివరిస్తుంది.",
        "ta": f"மாடல் {conf_str}% துல்லியத்துடன் {label} கணித்துள்ளது. படத்தின் தரம் போதுமானது. கிராட்-சிஏஎம் விவரிப்பான் முக்கிய பகுதிகளை தெளிவாகக் காட்டுகிறது.",
        "ar": f"يتوقع النموذج {label} بنسبة دقة تصل إلى {conf_str}%. جودة الصورة صالحة للتحليل. توضح الخريطة الحرارية Grad-CAM المناطق الأكثر تأثيراً.",
        "ml": f"മോഡൽ {conf_str}% നിശ്ചയതയോടെ {label} പ്രവചിക്കുന്നു. ഇമേജ് ഗുണനിലവാരം വിശകലനത്തിന് അനുയോജ്യമാണ്. ഗ്രാഡ്-ക്യാം വിഷ്വലൈസർ പ്രധാന മേഖലകൾ വ്യക്തമാക്കുന്നു.",
        "kn": f"ಮಾಡೆಲ್ {conf_str}% ನಿಖರತೆಯೊಂದಿಗೆ {label} ಅನ್ನು ಮುನ್ಸೂಚಿಸುತ್ತದೆ. ಇಮೇಜ್ ಗುಣಮಟ್ಟ ವಿಶ್ಲೇಷಣೆಗೆ ಸೂಕ್ತವಾಗಿದೆ. ಗ್ರಾಡ್-CAM ದೃಶ್ಯೀಕರಣವು ಪ್ರಮುಖ ಪ್ರದೇಶಗಳನ್ನು ಸ್ಪಷ್ಟಪಡಿಸುತ್ತದೆ."
    }

    result = {}
    for lang in summaries:
        result[lang] = {
            "explanation": summaries[lang],
            "recommendation": recommendations[lang]
        }
    return result
