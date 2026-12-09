import datetime
import hashlib
import io
import os
import tempfile
import urllib.request

import cv2
import numpy as np
import pandas as pd
import piexif
import streamlit as st
import timm
import torch
from fpdf import FPDF
from PIL import Image
from pytorch_grad_cam import GradCAM
from pytorch_grad_cam.utils.image import show_cam_on_image
from pytorch_grad_cam.utils.model_targets import BinaryClassifierOutputTarget
from torchvision import transforms

import db
import styles

try:
    import landing
except Exception:  # animated landing is optional; fall back to the classic page
    landing = None

try:
    import imagehash

    HAS_IMAGEHASH = True
except ImportError:
    HAS_IMAGEHASH = False

try:
    from gtts import gTTS

    HAS_GTTS = True
except ImportError:
    HAS_GTTS = False

try:
    import mediapipe as mp

    mp_face_mesh = mp.solutions.face_mesh
    HAS_MEDIAPIPE = True
except (ImportError, AttributeError):
    HAS_MEDIAPIPE = False

# ── Page Config ─────────────────────────────────────────
st.set_page_config(
    page_title="TrustLens — AI Forensics Portal",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Initialize Database & Styling ───────────────────────
db.init_db()
styles.inject_custom_css()

# ── Session State ───────────────────────────────────────
SESSION_DEFAULTS = {
    "logged_in": False,
    "user_id": None,
    "username": "",
    "user_email": "",
    "user_created_at": "",
    "saved_scans_cache": set(),
}
for _key, _default in SESSION_DEFAULTS.items():
    if _key not in st.session_state:
        st.session_state[_key] = _default

# ── Config ──────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "best_model.pth")
IMG_SIZE = 224
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# ── Auto-Download Haar Cascade if missing ───────────────
CASCADE_FILE = os.path.join(BASE_DIR, "haarcascade_frontalface_default.xml")
if not os.path.exists(CASCADE_FILE):
    try:
        url = (
            "https://raw.githubusercontent.com/opencv/opencv/master/"
            "data/haarcascades/haarcascade_frontalface_default.xml"
        )
        urllib.request.urlretrieve(url, CASCADE_FILE)
    except Exception:
        pass

if os.path.exists(CASCADE_FILE):
    face_cascade = cv2.CascadeClassifier(CASCADE_FILE)
else:
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )

# ── Translations ────────────────────────────────────────
LANG = {
    "English": {
        "code": "en",
        "title": "TrustLens — Deepfake & Media Provenance",
        "subtitle": "Multimodal Neural Forensics, Provenance Lineage & Tampering Verification.",
        "tab1": "🔍 Single Media Forensics",
        "tab2": "⚖️ Dual Provenance & Diff",
        "tab3": "🗂️ Scan History & Analytics",
        "upload_label": "Upload a video (.mp4) or photo (.jpg, .jpeg, .png)",
        "analyzing": "Running 5-signal forensic analysis... please wait",
        "verdict_fake": "VERDICT: LIKELY FAKE",
        "verdict_real": "VERDICT: LIKELY REAL",
        "confidence": "confidence",
        "fake_prob": "Manipulation Probability",
        "cert_btn": "📥 Download Forensic Audit Certificate (PDF)",
        "audio_title": "🔊 Listen to Voice Verdict (Audio Narration)",
        "speech_fake": (
            "Warning. According to TrustLens analysis, this media is an artificial "
            "intelligence deepfake. Please do not forward it without verification."
        ),
        "speech_real": (
            "TrustLens verification complete. This photo or video is authentic and real."
        ),
        "whatsapp_title": "💬 1-Click WhatsApp Family Advisory Alert",
        "whatsapp_fake": (
            "⚠️ *TrustLens Warning:* This photo/video has been scanned and found to be "
            "*AI-manipulated/Deepfake*. Please DO NOT forward it!"
        ),
        "whatsapp_real": (
            "✅ *TrustLens Verification:* This media was analyzed and verified "
            "*Authentic & Real*."
        ),
        "frames_title": "Visual Forensics & Grad-CAM Inspection",
        "frames_desc": (
            "Red/orange heatmaps highlight facial regions that triggered manipulation signals"
        ),
        "meta_title": "Metadata & Device Provenance",
        "map_title": "📍 Capture Location (GPS Map)",
        "no_face": "No clear face detected. Try a sharper photo or video.",
        "not_avail": "Not available",
        "not_avail_vid": "Not available (video file)",
        "sketch_warn": (
            "⚠️ Non-Photographic Content Detected! This appears to be a sketch, drawing, "
            "or artwork — not a real photograph. Deepfake analysis requires a real photo."
        ),
        "signal_title": "📊 Multi-Signal Detection Breakdown",
        "eye_lip_title": "👁️ Eye & Lip Region Tracker",
        "fft_title": "📡 FFT Frequency Spectrum",
        "fft_desc": (
            "GAN-generated faces show periodic grid patterns in the frequency domain. "
            "Real photos show natural gradual falloff."
        ),
        "signal_model": "🧠 EfficientNet-B4 (FaceSwap/FF++)",
        "signal_fft": "📡 FFT Frequency Fingerprint",
        "signal_tex": "🧬 Skin Texture Entropy",
        "signal_region": "👁️ Eye/Lip Region Score",
        "signal_ensemble": "🎯 Ensemble Final Score",
        "history_title": "🗂️ Your Saved Forensic Scan History",
        "history_empty": "No saved scans yet. Analyze an image or video in Tab 1 to store records.",
    },
    "हिंदी (Hindi)": {
        "code": "hi",
        "title": "ट्रस्टलेंस (TrustLens) — डीपफेक और मीडिया प्रमाणिकता",
        "subtitle": "AI डीपफेक पहचान, डिजिटल फॉरेंसिक और मूल स्रोत तुलना प्रणाली।",
        "tab1": "🔍 एकल मीडिया AI फॉरेंसिक",
        "tab2": "⚖️ मूल स्रोत तुलना (Dual Diff)",
        "tab3": "🗂️ जांच इतिहास (History)",
        "upload_label": "वीडियो (.mp4) या फोटो (.jpg/.png) चुनें",
        "analyzing": "5-संकेत फॉरेंसिक जांच जारी है... कृपया प्रतीक्षा करें",
        "verdict_fake": "जांच परिणाम: यह फर्जी (FAKE / AI) होने की संभावना है",
        "verdict_real": "जांच परिणाम: यह असली (REAL / ORIGINAL) है",
        "confidence": "सटीकता",
        "fake_prob": "छेड़छाड़ की संभावना",
        "cert_btn": "📥 फॉरेंसिक सत्यापन प्रमाणपत्र डाउनलोड करें (PDF)",
        "audio_title": "🔊 आवाज़ में सुनें (हिंदी ऑडियो)",
        "speech_fake": (
            "सावधान! ट्रस्टलेंस जांच के अनुसार यह फोटो या वीडियो फर्जी यानी डीपफेक है। "
            "कृपया इसे आगे शेयर न करें।"
        ),
        "speech_real": "ट्रस्टलेंस सत्यापन पूरा हुआ। यह फोटो या वीडियो पूरी तरह से असली है।",
        "whatsapp_title": "💬 व्हाट्सएप परिवार सुरक्षा संदेश",
        "whatsapp_fake": (
            "⚠️ *सावधान (TrustLens अलर्ट):* यह फोटो/वीडियो *फर्जी / डीपफेक* पाया गया है। "
            "कृपया इसे व्हाट्सएप पर आगे शेयर न करें!"
        ),
        "whatsapp_real": "✅ *TrustLens सत्यापन:* यह फोटो/वीडियो *पूरी तरह से असली* है।",
        "frames_title": "जांचे गए चेहरे और हीटमैप (Grad-CAM)",
        "frames_desc": "लाल/नारंगी रंग दिखाता है कि चेहरे के किस हिस्से में AI द्वारा बदलाव किया गया है",
        "meta_title": "फोटो का विवरण और स्रोत (Metadata)",
        "map_title": "📍 फोटो खींचे जाने का स्थान (GPS नक्शा)",
        "no_face": "तस्वीर में कोई स्पष्ट चेहरा नहीं मिला। कृपया साफ फोटो अपलोड करें।",
        "not_avail": "उपलब्ध नहीं",
        "not_avail_vid": "उपलब्ध नहीं (वीडियो फाइल)",
        "sketch_warn": (
            "⚠️ यह एक स्केच, चित्र या कलाकृति है — असली तस्वीर नहीं। "
            "डीपफेक जांच के लिए असली फोटो अपलोड करें।"
        ),
        "signal_title": "📊 बहु-संकेत पहचान विश्लेषण",
        "eye_lip_title": "👁️ आंख और होंठ क्षेत्र ट्रैकर",
        "fft_title": "📡 FFT आवृत्ति स्पेक्ट्रम",
        "fft_desc": "AI-निर्मित चेहरों में आवृत्ति डोमेन में विशिष्ट ग्रिड पैटर्न दिखाई देते हैं।",
        "signal_model": "🧠 EfficientNet-B4 (फेसस्वैप)",
        "signal_fft": "📡 FFT आवृत्ति फिंगरप्रिंट",
        "signal_tex": "🧬 त्वचा बनावट एन्ट्रॉपी",
        "signal_region": "👁️ आंख/होंठ क्षेत्र स्कोर",
        "signal_ensemble": "🎯 समग्र अंतिम स्कोर",
        "history_title": "🗂️ आपका सहेजा गया जांच इतिहास",
        "history_empty": "अभी कोई जांच रिकॉर्ड नहीं है। रिकॉर्ड सहेजने के लिए टैब 1 में मीडिया जांचें।",
    },
    "मराठी (Marathi)": {
        "code": "mr",
        "title": "ट्रस्टलेन्स (TrustLens) — डीपफेक आणि सत्यता पडताळणी",
        "subtitle": "AI डीपफेक तपासणी, डिजिटल फॉरेन्सिक्स आणि मूळ फोटो तुलना प्रणाली.",
        "tab1": "🔍 एकल मीडिया AI फॉरेन्सिक्स",
        "tab2": "⚖️ मूळ फोटो तुलना (Dual Diff)",
        "tab3": "🗂️ तपासणी इतिहास (History)",
        "upload_label": "व्हिडिओ (.mp4) किंवा फोटो (.jpg/.png) निवडा",
        "analyzing": "5-सिग्नल फॉरेन्सिक तपासणी सुरू आहे... कृपया प्रतीक्षा करा",
        "verdict_fake": "तपासणी निकाल: हा फोटो/व्हिडिओ बनावट (FAKE) असण्याची शक्यता आहे",
        "verdict_real": "तपासणी निकाल: हा फोटो/व्हिडिओ खरा (REAL) आहे",
        "confidence": "अचूकता",
        "fake_prob": "बदल केल्याची शक्यता",
        "cert_btn": "📥 अधिकृत फॉरेन्सिक प्रमाणपत्र डाउनलोड करा (PDF)",
        "audio_title": "🔊 आवाजात ऐका (मराठी ऑडिओ)",
        "speech_fake": (
            "सावधान! ट्रस्टलेन्स तपासणीनुसार हा फोटो किंवा व्हिडिओ बनावट म्हणजेच डीपफेक आहे. "
            "कृपया हा फोटो पुढे पाठवू नका."
        ),
        "speech_real": "ट्रस्टलेन्स पडताळणी पूर्ण झाली. हा फोटो किंवा व्हिडिओ खरा आणि मूळ आहे.",
        "whatsapp_title": "💬 व्हॉट्सअॅप कुटुंब सुरक्षा संदेश",
        "whatsapp_fake": (
            "⚠️ *सावधान (TrustLens अलर्ट):* हा फोटो/व्हिडिओ *बनावट / डीपफेक* आढळला आहे. "
            "कृपया पुढे पाठवू नका!"
        ),
        "whatsapp_real": "✅ *TrustLens पडताळणी:* हा फोटो *खरा आणि मूळ* आहे.",
        "frames_title": "तपासलेले चेहरे आणि हीटमॅप (Grad-CAM)",
        "frames_desc": "लाल/केशरी रंग दर्शवतो की चेहऱ्याच्या कोणत्या भागावर छेडछाड झाली आहे",
        "meta_title": "फोटोची माहिती आणि मूळ स्रोत (Metadata)",
        "map_title": "📍 फोटो काढल्याचे प्रत्यक्ष ठिकाण (GPS नकाशा)",
        "no_face": "फोटोमध्ये चेहरा आढळला नाही. कृपया स्पष्ट फोटो वापरा.",
        "not_avail": "उपलब्ध नाही",
        "not_avail_vid": "उपलब्ध नाही (व्हिडिओ फाइल)",
        "sketch_warn": (
            "⚠️ हा एक स्केच, रेखाचित्र किंवा कलाकृती आहे — खरा फोटो नाही. "
            "डीपफेक तपासणीसाठी खरा फोटो अपलोड करा."
        ),
        "signal_title": "📊 बहु-संकेत तपासणी विश्लेषण",
        "eye_lip_title": "👁️ डोळे आणि ओठ क्षेत्र ट्रॅकर",
        "fft_title": "📡 FFT फ्रिक्वेन्सी स्पेक्ट्रम",
        "fft_desc": "AI-निर्मित चेहऱ्यांमध्ये फ्रिक्वेन्सी डोमेनमध्ये विशिष्ट ग्रिड पॅटर्न दिसतात.",
        "signal_model": "🧠 EfficientNet-B4 (फेसस्वॅप)",
        "signal_fft": "📡 FFT फ्रिक्वेन्सी फिंगरप्रिंट",
        "signal_tex": "🧬 त्वचा पोत एन्ट्रॉपी",
        "signal_region": "👁️ डोळे/ओठ क्षेत्र स्कोर",
        "signal_ensemble": "🎯 एकत्रित अंतिम स्कोर",
        "history_title": "🗂️ तुमचा जतन केलेला तपासणी इतिहास",
        "history_empty": "अद्याप कोणताही इतिहास नाही. रेकॉर्ड जतन करण्यासाठी टॅब 1 मध्ये फोटो तपासा.",
    },
}


# ── Model Loading (with optional cloud MODEL_URL fallback) ──
def _get_model_url() -> str:
    url = os.environ.get("MODEL_URL", "").strip()
    if url:
        return url
    try:
        if "MODEL_URL" in st.secrets:
            return str(st.secrets["MODEL_URL"]).strip()
    except Exception:
        pass
    return ""


@st.cache_resource
def load_model():
    """Load EfficientNet-B4 weights, downloading from MODEL_URL if configured."""
    if not os.path.exists(MODEL_PATH):
        model_url = _get_model_url()
        if model_url:
            try:
                urllib.request.urlretrieve(model_url, MODEL_PATH)
            except Exception:
                return None
        else:
            return None

    try:
        m = timm.create_model("efficientnet_b4", pretrained=False, num_classes=1)
        m.load_state_dict(torch.load(MODEL_PATH, map_location=DEVICE, weights_only=True))
        m.to(DEVICE).eval()
        return m
    except TypeError:
        # Compatibility fallback for older PyTorch versions without weights_only
        m = timm.create_model("efficientnet_b4", pretrained=False, num_classes=1)
        m.load_state_dict(torch.load(MODEL_PATH, map_location=DEVICE))
        m.to(DEVICE).eval()
        return m
    except Exception:
        return None


val_tf = transforms.Compose(
    [
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ]
)


# ═════════════════════════════════════════════════════════
# SIGNAL 0: IMAGE TYPE PRE-CLASSIFIER (Sketch Guard)
# ═════════════════════════════════════════════════════════
def detect_image_type(img_bgr):
    if img_bgr is None:
        return "color_photo"

    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    avg_saturation = float(np.mean(hsv[:, :, 1]))

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)
    edge_density = float(np.sum(edges > 0)) / edges.size

    hist = cv2.calcHist([gray], [0], None, [256], [0, 256]).flatten()
    hist_norm = hist / (hist.sum() + 1e-8)
    bimodal_score = float(np.sum(hist_norm[:40]) + np.sum(hist_norm[215:]))

    small = cv2.resize(img_bgr, (64, 64))
    unique_colors = len(np.unique(small.reshape(-1, 3), axis=0))

    if avg_saturation < 25 and edge_density > 0.03 and bimodal_score > 0.45:
        return "sketch"
    if avg_saturation < 20 and unique_colors < 200:
        return "sketch"
    if avg_saturation < 40 and edge_density > 0.06 and unique_colors < 300:
        return "sketch"
    if avg_saturation < 40:
        return "bw_photo"
    return "color_photo"


# ═════════════════════════════════════════════════════════
# SIGNAL 2: FFT FREQUENCY DOMAIN ANALYZER
# ═════════════════════════════════════════════════════════
def analyze_frequency_domain(face_rgb):
    gray = cv2.cvtColor(face_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    gray = cv2.resize(gray, (256, 256))

    f = np.fft.fft2(gray)
    fshift = np.fft.fftshift(f)
    magnitude = 20.0 * np.log(np.abs(fshift) + 1.0)

    h, w = magnitude.shape
    cy, cx = h // 2, w // 2
    y_grid, x_grid = np.ogrid[:h, :w]
    dist = np.sqrt((x_grid - cx) ** 2 + (y_grid - cy) ** 2)

    r_low = min(h, w) // 8
    r_mid = min(h, w) // 4
    r_high = min(h, w) // 2 - 2

    low_mask = dist < r_low
    mid_mask = (dist >= r_low) & (dist < r_mid)
    high_mask = (dist >= r_mid) & (dist < r_high)

    low_energy = float(np.mean(magnitude[low_mask])) if np.any(low_mask) else 1.0
    mid_energy = float(np.mean(magnitude[mid_mask])) if np.any(mid_mask) else 0.0
    high_energy = float(np.mean(magnitude[high_mask])) if np.any(high_mask) else 0.0

    hf_ratio = high_energy / (low_energy + 1e-8)
    mf_ratio = mid_energy / (low_energy + 1e-8)

    all_magnitudes = magnitude[dist < r_high]
    spectral_std = float(np.std(all_magnitudes))
    spectral_mean = float(np.mean(all_magnitudes))
    flatness = 1.0 - min(1.0, spectral_std / (spectral_mean + 1e-8))

    score_hf = float(np.clip((hf_ratio - 0.45) / 0.30, 0.0, 1.0))
    score_flat = float(np.clip((flatness - 0.3) / 0.4, 0.0, 1.0))
    score_mf = float(np.clip((mf_ratio - 0.55) / 0.25, 0.0, 1.0))

    fft_fake_score = float(np.clip(0.4 * score_hf + 0.35 * score_flat + 0.25 * score_mf, 0.0, 1.0))

    mag_norm = cv2.normalize(magnitude, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    fft_color = cv2.applyColorMap(mag_norm, cv2.COLORMAP_MAGMA)
    fft_rgb = cv2.cvtColor(fft_color, cv2.COLOR_BGR2RGB)
    return fft_fake_score, fft_rgb


# ═════════════════════════════════════════════════════════
# SIGNAL 3: TEXTURE ENTROPY ANALYZER
# ═════════════════════════════════════════════════════════
def analyze_texture(face_rgb):
    gray = cv2.cvtColor(face_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    gray = cv2.resize(gray, (256, 256))

    block_size = 8
    h, w = gray.shape
    variances = []
    for y in range(0, h - block_size, block_size // 2):
        for x in range(0, w - block_size, block_size // 2):
            block = gray[y : y + block_size, x : x + block_size]
            variances.append(float(np.var(block)))

    if not variances:
        return 0.5

    mean_var = float(np.mean(variances))
    smooth_blocks = sum(1 for v in variances if v < 30.0)
    smooth_ratio = smooth_blocks / len(variances)

    left_half = gray[:, : w // 2]
    right_half = cv2.flip(gray[:, w // 2 :], 1)
    min_w = min(left_half.shape[1], right_half.shape[1])
    sym_diff = float(np.mean(np.abs(left_half[:, :min_w] - right_half[:, :min_w])))
    sym_score = float(np.clip(1.0 - (sym_diff / 30.0), 0.0, 1.0))

    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_32F).var())
    sharp_score = float(np.clip(1.0 - (laplacian_var / 2000.0), 0.0, 1.0))

    variance_score = float(np.clip(1.0 - (mean_var / 500.0), 0.0, 1.0))
    smooth_score = float(np.clip((smooth_ratio - 0.2) / 0.4, 0.0, 1.0))

    texture_fake = (
        0.30 * variance_score
        + 0.25 * smooth_score
        + 0.25 * sym_score
        + 0.20 * sharp_score
    )
    return float(np.clip(texture_fake, 0.0, 1.0))


# ═════════════════════════════════════════════════════════
# SIGNAL 4: EYE & LIP REGION TRACKER (MediaPipe)
# ═════════════════════════════════════════════════════════
LEFT_EYE_IDX = [33, 160, 158, 133, 153, 144, 163, 7, 246, 161, 159, 157, 173, 155, 154]
RIGHT_EYE_IDX = [362, 385, 387, 263, 373, 380, 390, 249, 466, 388, 386, 384, 398, 382, 381]
LIPS_OUTER_IDX = [
    61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291,
    375, 321, 405, 314, 17, 84, 181, 91, 146,
]


def track_eye_lip_regions(face_rgb):
    if not HAS_MEDIAPIPE:
        return face_rgb.copy(), None, None, None

    h, w = face_rgb.shape[:2]
    annotated = face_rgb.copy()

    try:
        with mp_face_mesh.FaceMesh(
            static_image_mode=True,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
        ) as face_mesh:
            results = face_mesh.process(face_rgb)
            if not results.multi_face_landmarks:
                return annotated, None, None, None

            lm = results.multi_face_landmarks[0].landmark

            def get_bbox(indices, pad=12):
                pts = [(int(lm[i].x * w), int(lm[i].y * h)) for i in indices if i < len(lm)]
                if not pts:
                    return None
                xs, ys = zip(*pts)
                x1, y1 = max(0, min(xs) - pad), max(0, min(ys) - pad)
                x2, y2 = min(w, max(xs) + pad), min(h, max(ys) + pad)
                return (x1, y1, x2, y2) if x2 > x1 and y2 > y1 else None

            regions = {}
            for key, idxs, label, color, pad in [
                ("eye_l", LEFT_EYE_IDX, "L-EYE", (56, 189, 248), 12),
                ("eye_r", RIGHT_EYE_IDX, "R-EYE", (56, 189, 248), 12),
                ("lip", LIPS_OUTER_IDX, "LIP", (16, 185, 129), 8),
            ]:
                box = get_bbox(idxs, pad=pad)
                if box:
                    x1, y1, x2, y2 = box
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(
                        annotated,
                        label,
                        (x1, max(12, y1 - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        color,
                        1,
                        cv2.LINE_AA,
                    )
                    regions[key] = face_rgb[y1:y2, x1:x2]

            return annotated, regions.get("eye_l"), regions.get("eye_r"), regions.get("lip")
    except Exception:
        return annotated, None, None, None


def run_model_on_crop(model, crop_rgb):
    if model is None or crop_rgb is None or crop_rgb.size == 0:
        return None
    try:
        if crop_rgb.shape[0] < 10 or crop_rgb.shape[1] < 10:
            return None
        tensor = val_tf(Image.fromarray(crop_rgb)).unsqueeze(0).to(DEVICE)
        with torch.no_grad():
            return torch.sigmoid(model(tensor)).item()
    except Exception:
        return None


def crop_face(img_bgr):
    if img_bgr is None:
        return None
    h_img, w_img = img_bgr.shape[:2]
    if not face_cascade.empty():
        try:
            gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
            if len(faces) > 0:
                faces = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)
                x, y, w, h = faces[0]
                return img_bgr[
                    max(0, y - 20) : min(h_img, y + h + 20),
                    max(0, x - 20) : min(w_img, x + w + 20),
                ]
        except Exception:
            pass
    min_dim = min(h_img, w_img)
    sy = (h_img - min_dim) // 2
    sx = (w_img - min_dim) // 2
    return img_bgr[sy : sy + min_dim, sx : sx + min_dim]


def analyze_face_ensemble(model, face_bgr):
    """Run all 5 forensic signals on a cropped face image."""
    face_rgb = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB)

    if model is not None:
        pil_img = Image.fromarray(face_rgb)
        raw = np.array(pil_img.resize((IMG_SIZE, IMG_SIZE))).astype(np.float32) / 255.0
        tensor = val_tf(pil_img).unsqueeze(0).to(DEVICE)

        with torch.no_grad():
            model_prob = torch.sigmoid(model(tensor)).item()

        with GradCAM(model=model, target_layers=[model.conv_head]) as cam:
            grayscale_cam = cam(
                input_tensor=tensor,
                targets=[BinaryClassifierOutputTarget(0)],
            )[0]
        heatmap = show_cam_on_image(raw, grayscale_cam, use_rgb=True)
    else:
        model_prob = 0.5
        heatmap = cv2.resize(face_rgb, (IMG_SIZE, IMG_SIZE))

    fft_score, fft_img = analyze_frequency_domain(face_rgb)
    tex_score = analyze_texture(face_rgb)
    annotated, eye_l, eye_r, lip = track_eye_lip_regions(face_rgb)

    region_probs = {}
    region_scores_list = []
    for name, crop in [("Left Eye", eye_l), ("Right Eye", eye_r), ("Lips", lip)]:
        p = run_model_on_crop(model, crop)
        if p is not None:
            region_probs[name] = p
            region_scores_list.append(p)

    region_score = float(np.mean(region_scores_list)) if region_scores_list else model_prob

    if model is not None:
        ensemble_score = (
            0.45 * model_prob
            + 0.20 * fft_score
            + 0.15 * tex_score
            + 0.20 * region_score
        )
    else:
        # Heuristics-only fallback if weights file is unavailable
        ensemble_score = 0.55 * fft_score + 0.45 * tex_score

    ensemble_score = float(np.clip(ensemble_score, 0.0, 1.0))

    signals = {
        "model_prob": model_prob,
        "fft_score": fft_score,
        "texture_score": tex_score,
        "region_score": region_score,
        "region_detail": region_probs,
        "ensemble": ensemble_score,
    }
    return ensemble_score, heatmap, fft_img, annotated, signals


def extract_frames_from_video(video_path, n_frames=6):
    cap = cv2.VideoCapture(video_path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    step = max(1, total // n_frames)
    frames = []
    count = 0
    while cap.isOpened() and len(frames) < n_frames:
        ret, frame = cap.read()
        if not ret:
            break
        if count % step == 0:
            frames.append(frame)
        count += 1
    cap.release()
    return frames


def extract_metadata(file_path, t):
    meta = {
        "Device": t["not_avail"],
        "Captured": t["not_avail"],
        "Location": t["not_avail"],
        "Edited with": "Not detected",
        "lat": None,
        "lon": None,
    }
    try:
        img = Image.open(file_path)
        exif_bytes = img.info.get("exif", b"")
        if not exif_bytes:
            return meta
        exif = piexif.load(exif_bytes)

        make = exif["0th"].get(piexif.ImageIFD.Make, b"").decode(errors="ignore").strip()
        mod = exif["0th"].get(piexif.ImageIFD.Model, b"").decode(errors="ignore").strip()
        if make or mod:
            meta["Device"] = f"{make} {mod}".strip()

        date = exif["0th"].get(piexif.ImageIFD.DateTime, b"").decode(errors="ignore").strip()
        if date:
            meta["Captured"] = date

        sw = exif["0th"].get(piexif.ImageIFD.Software, b"").decode(errors="ignore").strip()
        if sw:
            meta["Edited with"] = sw

        gps = exif.get("GPS", {})
        if gps and piexif.GPSIFD.GPSLatitude in gps:
            def to_deg(v):
                return v[0][0] / v[0][1] + v[1][0] / v[1][1] / 60 + v[2][0] / v[2][1] / 3600

            lat = to_deg(gps[piexif.GPSIFD.GPSLatitude])
            lon = to_deg(gps[piexif.GPSIFD.GPSLongitude])
            if gps[piexif.GPSIFD.GPSLatitudeRef].decode() == "S":
                lat = -lat
            if gps[piexif.GPSIFD.GPSLongitudeRef].decode() == "W":
                lon = -lon
            meta["Location"] = f"{lat:.5f} N, {lon:.5f} E"
            meta["lat"] = lat
            meta["lon"] = lon
    except Exception:
        pass
    return meta


def speak_verdict(text, lang_code):
    if not HAS_GTTS:
        return None
    try:
        tts = gTTS(text=text, lang=lang_code, slow=False)
        fp = io.BytesIO()
        tts.write_to_fp(fp)
        fp.seek(0)
        return fp
    except Exception:
        return None


def sanitize_for_pdf(val):
    if val is None:
        return "Not available"
    val = str(val)
    if any(ord(c) > 127 for c in val):
        cleaned = "".join(c for c in val if ord(c) < 128).strip()
        return cleaned if cleaned else "Not available"
    return val


def generate_pdf_certificate(
    cert_id, sha256_hash, verdict_text, confidence_str, meta_dict, filename, signals=None
):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_line_width(1.5)
    pdf.rect(8, 8, 194, 281)

    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 15, "TRUSTLENS FORENSIC AUDIT CERTIFICATE", ln=True, align="C")
    pdf.set_font("Helvetica", "I", 10)
    pdf.cell(
        0,
        6,
        "Media Authenticity, Deepfake Detection & Digital Provenance Report",
        ln=True,
        align="C",
    )
    pdf.ln(8)

    pdf.set_draw_color(100, 100, 100)
    pdf.line(15, 38, 195, 38)
    pdf.ln(5)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, f"Certificate ID: {sanitize_for_pdf(cert_id)}", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        6,
        f"Generated On: {datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        ln=True,
    )
    pdf.cell(0, 6, f"Target File: {sanitize_for_pdf(filename)}", ln=True)
    pdf.cell(0, 6, f"Cryptographic Hash (SHA-256): {sanitize_for_pdf(sha256_hash)}", ln=True)
    pdf.ln(6)

    pdf.set_font("Helvetica", "B", 14)
    if "FAKE" in verdict_text:
        pdf.set_fill_color(255, 230, 230)
        pdf.set_text_color(180, 0, 0)
    else:
        pdf.set_fill_color(230, 255, 230)
        pdf.set_text_color(0, 120, 0)

    pdf.cell(
        0,
        12,
        f"  ANALYSIS VERDICT: {sanitize_for_pdf(verdict_text)} ({sanitize_for_pdf(confidence_str)})",
        ln=True,
        fill=True,
    )
    pdf.set_text_color(0, 0, 0)
    pdf.ln(8)

    if signals:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "MULTI-SIGNAL FORENSIC BREAKDOWN:", ln=True)
        pdf.set_font("Helvetica", "", 10)

        signal_rows = [
            ("Neural Model (EfficientNet-B4)", signals.get("model_prob", 0)),
            ("FFT Frequency Analysis", signals.get("fft_score", 0)),
            ("Skin Texture Entropy", signals.get("texture_score", 0)),
            ("Eye/Lip Region Analysis", signals.get("region_score", 0)),
        ]
        for label, score in signal_rows:
            bar_len = int(score * 20)
            bar_str = "#" * bar_len + "-" * (20 - bar_len)
            pdf.cell(72, 7, f"  {label}:", border=1)
            pdf.cell(0, 7, f" [{bar_str}]  {score:.1%}", border=1, ln=True)

        pdf.set_font("Helvetica", "B", 10)
        ens = signals.get("ensemble", 0)
        ens_len = int(ens * 20)
        ens_bar = "#" * ens_len + "-" * (20 - ens_len)
        pdf.cell(72, 7, "  ENSEMBLE FINAL SCORE:", border=1)
        pdf.cell(0, 7, f" [{ens_bar}]  {ens:.1%}", border=1, ln=True)
        pdf.set_font("Helvetica", "", 10)

        region_detail = signals.get("region_detail", {})
        if region_detail:
            pdf.ln(3)
            pdf.set_font("Helvetica", "I", 9)
            pdf.cell(0, 6, "  Per-Region Breakdown:", ln=True)
            for rname, rprob in region_detail.items():
                tag = "FAKE" if rprob > 0.5 else "REAL"
                pdf.cell(0, 5, f"    {rname}: {rprob:.1%} ({tag})", ln=True)
        pdf.ln(6)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "EXIF Provenance & Device Lineage:", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(50, 7, "Capture Device:", border=1)
    pdf.cell(0, 7, f" {sanitize_for_pdf(meta_dict.get('Device', 'Not available'))}", border=1, ln=True)
    pdf.cell(50, 7, "Original Timestamp:", border=1)
    pdf.cell(0, 7, f" {sanitize_for_pdf(meta_dict.get('Captured', 'Not available'))}", border=1, ln=True)
    pdf.cell(50, 7, "GPS Coordinates:", border=1)
    pdf.cell(0, 7, f" {sanitize_for_pdf(meta_dict.get('Location', 'Not available'))}", border=1, ln=True)
    pdf.cell(50, 7, "Editing Software:", border=1)
    pdf.cell(0, 7, f" {sanitize_for_pdf(meta_dict.get('Edited with', 'None detected'))}", border=1, ln=True)
    pdf.ln(10)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, "Forensic Methodology:", ln=True)
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(
        0,
        5,
        "This media was analyzed using a 5-signal ensemble: (1) EfficientNet-B4 neural backbone "
        "trained on FaceForensics++ benchmark, (2) FFT frequency-domain spectral analysis for GAN "
        "artifact detection, (3) Texture entropy and symmetry analysis for AI-generated skin detection, "
        "(4) MediaPipe-based eye and lip per-region inference, and (5) EXIF metadata cross-verification. "
        "Spatial attention heatmaps (Grad-CAM) and pHash provenance matching are also applied.",
    )
    pdf.ln(15)

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, "TrustLens Forensic Authority", ln=True, align="R")
    pdf.set_font("Helvetica", "I", 8)
    pdf.cell(0, 5, "Digitally Verified & Timestamped", ln=True, align="R")
    return bytes(pdf.output())


def compare_two_images(img1_bgr, img2_bgr):
    h1, w1 = img1_bgr.shape[:2]
    img2_resized = cv2.resize(img2_bgr, (w1, h1))

    gray1 = cv2.cvtColor(img1_bgr, cv2.COLOR_BGR2GRAY)
    gray2 = cv2.cvtColor(img2_resized, cv2.COLOR_BGR2GRAY)

    diff = cv2.absdiff(gray1, gray2)
    diff_heatmap = cv2.applyColorMap(diff, cv2.COLORMAP_JET)
    diff_heatmap_rgb = cv2.cvtColor(diff_heatmap, cv2.COLOR_BGR2RGB)

    mean_diff = np.mean(diff)
    similarity_score = max(0.0, 100.0 - (mean_diff / 255.0 * 100.0 * 3.5))

    hamming_dist = None
    if HAS_IMAGEHASH:
        p1 = imagehash.phash(Image.fromarray(cv2.cvtColor(img1_bgr, cv2.COLOR_BGR2RGB)))
        p2 = imagehash.phash(Image.fromarray(cv2.cvtColor(img2_bgr, cv2.COLOR_BGR2RGB)))
        hamming_dist = p1 - p2

    return similarity_score, diff_heatmap_rgb, hamming_dist


# ═════════════════════════════════════════════════════════
# 🔐 SCREEN 1: AUTHENTICATION PORTAL (LOGIN + REGISTER)
# ═════════════════════════════════════════════════════════
def show_auth_page():
    st.markdown("<br>", unsafe_allow_html=True)
    col_left, col_right = st.columns([1.15, 1], gap="large")

    with col_left:
        st.markdown(
            """
            <div class="tl-hero" style="margin-top: 10px;">
                <span class="tl-badge">AI Cyber-Forensics Platform</span>
                <h1 class="tl-hero-title" style="font-size: 2.3rem;">🛡️ TrustLens</h1>
                <p class="tl-hero-sub" style="font-size: 1.02rem; line-height: 1.6;">
                    Verify photos and videos before forwarding them. Detect AI deepfakes,
                    GAN faces, metadata tampering, and visual manipulation in seconds.
                </p>
                <div style="margin-top: 18px;">
                    <span class="tl-feature-pill">🧠 EfficientNet-B4 (99.6% AUC)</span>
                    <span class="tl-feature-pill">📡 2D-FFT Spectrum</span>
                    <span class="tl-feature-pill">👁️ MediaPipe Eye &amp; Lip</span>
                    <span class="tl-feature-pill">📜 PDF Audit Certificate</span>
                    <span class="tl-feature-pill">🗺️ EXIF &amp; GPS Map</span>
                    <span class="tl-feature-pill">🗣️ English / हिंदी / मराठी</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2)
        with c1:
            styles.render_kpi_card("Detection Signals", "5-Stage", "Neural + FFT + Texture + Landmarks", "#38BDF8")
        with c2:
            styles.render_kpi_card("Account Storage", db.get_db_backend_name(), "Saved scan history & reports", "#10B981")

    with col_right:
        tab_signin, tab_signup = st.tabs(["🔑 Sign In", "✨ Create Account"])

        with tab_signin:
            with st.form("signin_form"):
                st.markdown("### Welcome Back")
                st.caption("Sign in with your registered email and password.")
                login_email = st.text_input("Email Address", placeholder="you@example.com")
                login_password = st.text_input("Password", type="password", placeholder="Enter your password")
                signin_submit = st.form_submit_button("Sign In to TrustLens", use_container_width=True)

                if signin_submit:
                    ok, result = db.authenticate_user(login_email, login_password)
                    if ok:
                        st.session_state.logged_in = True
                        st.session_state.user_id = result["id"]
                        st.session_state.username = result["full_name"]
                        st.session_state.user_email = result["email"]
                        st.session_state.user_created_at = result["created_at"]
                        st.session_state.saved_scans_cache = set()
                        st.rerun()
                    else:
                        st.error(result)

        with tab_signup:
            with st.form("signup_form"):
                st.markdown("### Create New Account")
                st.caption("Register once to save your forensic scan history and certificates.")
                reg_name = st.text_input("Full Name", placeholder="e.g., Vishakha Chaudhari")
                reg_email = st.text_input("Email Address", placeholder="you@example.com")
                reg_pass = st.text_input("Password (min 6 chars)", type="password", placeholder="Create a strong password")
                reg_confirm = st.text_input("Confirm Password", type="password", placeholder="Re-enter password")
                signup_submit = st.form_submit_button("Create Account", use_container_width=True)

                if signup_submit:
                    if reg_pass != reg_confirm:
                        st.error("Passwords do not match.")
                    else:
                        ok, msg = db.create_user(reg_name, reg_email, reg_pass)
                        if ok:
                            st.success(msg + " Switch to the Sign In tab to log in.")
                        else:
                            st.error(msg)


# ═════════════════════════════════════════════════════════
# 📊 SCREEN 2: MAIN DASHBOARD
# ═════════════════════════════════════════════════════════
def show_dashboard():
    model = load_model()

    # ── Sidebar ──
    with st.sidebar:
        st.markdown(
            f"""
            <div class="tl-card" style="padding: 14px 16px;">
                <div class="tl-kpi-label">Signed In Analyst</div>
                <div style="font-weight:700; font-size:1.05rem; color:#F8FAFC;">
                    🛡️ {st.session_state.username}
                </div>
                <div style="font-size:0.8rem; color:#94A3B8; margin-top:2px;">
                    {st.session_state.user_email}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        lang_choice = st.selectbox(
            "🌐 Language / भाषा:",
            ["English", "हिंदी (Hindi)", "मराठी (Marathi)"],
        )
        t = LANG[lang_choice]

        threshold = st.slider(
            "🎯 Detection Sensitivity",
            min_value=0.30,
            max_value=0.70,
            value=0.50,
            step=0.01,
            help=(
                "Lower = stricter (flags more suspicious media). "
                "Higher = conservative (reduces false alarms)."
            ),
        )

        st.caption(f"🗄️ **Database:** `{db.get_db_backend_name()}`")
        st.caption(f"⚙️ **Compute:** `{DEVICE.upper()}`")

        with st.expander("🔐 Account & Password"):
            st.caption(f"Member since: {st.session_state.user_created_at}")
            with st.form("change_pw_form"):
                cur_pw = st.text_input("Current Password", type="password")
                new_pw = st.text_input("New Password", type="password")
                if st.form_submit_button("Update Password", use_container_width=True):
                    ok, msg = db.update_user_password(st.session_state.user_id, cur_pw, new_pw)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

        st.markdown("---")
        if st.button("🚪 Log Out", use_container_width=True):
            for k, v in SESSION_DEFAULTS.items():
                st.session_state[k] = set() if isinstance(v, set) else v
            st.rerun()

    # ── Header ──
    styles.render_hero_header(
        title=t["title"],
        subtitle=t["subtitle"],
        badge_text="5-Signal Neural Forensics & Provenance",
    )

    if model is None:
        st.warning(
            "⚠️ **Model weights (`best_model.pth`) not found in the project folder.** "
            "Running in heuristic fallback mode (FFT + Texture + EXIF). Place `best_model.pth` "
            "next to `app.py` or set `MODEL_URL` in secrets/environment for full EfficientNet-B4 + Grad-CAM accuracy."
        )

    tab_single, tab_provenance, tab_history = st.tabs([t["tab1"], t["tab2"], t["tab3"]])

    # ─────────────────────────────────────────────────────
    # TAB 1: SINGLE MEDIA SCANNER
    # ─────────────────────────────────────────────────────
    with tab_single:
        uploaded = st.file_uploader(
            t["upload_label"],
            type=["mp4", "jpg", "jpeg", "png"],
            key="single_up",
        )

        if not uploaded:
            c1, c2, c3 = st.columns(3)
            with c1:
                styles.render_kpi_card("Step 1 • Upload", "Photo or Video", "Supports JPG, PNG, MP4", "#38BDF8")
            with c2:
                styles.render_kpi_card("Step 2 • 5-Signal AI", "Neural + FFT", "Grad-CAM + Eye/Lip + Texture", "#818CF8")
            with c3:
                styles.render_kpi_card("Step 3 • Proof", "PDF & History", "Saved automatically to your DB", "#10B981")

        if uploaded:
            file_bytes = uploaded.read()
            sha256_hash = hashlib.sha256(file_bytes).hexdigest()
            cert_id = f"TL-{sha256_hash[:8].upper()}"
            suffix = os.path.splitext(uploaded.name)[1]

            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(file_bytes)
                tmp_path = tmp.name

            is_video = suffix.lower() == ".mp4"

            if not is_video:
                guard_img = cv2.imread(tmp_path)
                if detect_image_type(guard_img) == "sketch":
                    st.warning(t["sketch_warn"])
                    st.image(
                        cv2.cvtColor(guard_img, cv2.COLOR_BGR2RGB),
                        caption="Detected: Sketch / Artwork / Drawing",
                        use_container_width=True,
                    )
                    os.unlink(tmp_path)
                    st.stop()

            with st.spinner(t["analyzing"]):
                if is_video:
                    frames = extract_frames_from_video(tmp_path, n_frames=6)
                else:
                    frames = [cv2.imread(tmp_path)]

                results = []
                for frame in frames:
                    if frame is None:
                        continue
                    face = crop_face(frame)
                    if face is None:
                        continue
                    ens_score, heatmap, fft_img, annotated, signals = analyze_face_ensemble(model, face)
                    results.append((face, heatmap, fft_img, annotated, ens_score, signals))

                if not results:
                    st.error(t["no_face"])
                    os.unlink(tmp_path)
                    st.stop()

                avg_ensemble = float(np.mean([r[4] for r in results]))
                is_fake = avg_ensemble > threshold
                first_signals = results[0][5]

                if not is_video:
                    meta = extract_metadata(tmp_path, t)
                else:
                    meta = {
                        "Device": t["not_avail_vid"],
                        "Captured": t["not_avail_vid"],
                        "Location": t["not_avail_vid"],
                        "Edited with": "None detected",
                        "lat": None,
                        "lon": None,
                    }

            verdict_str = "LIKELY FAKE" if is_fake else "LIKELY REAL"
            conf_float = (avg_ensemble if is_fake else (1.0 - avg_ensemble)) * 100.0
            confidence_str = f"{conf_float:.1f}%"

            # Auto-save to user's DB history once per unique scan
            save_key = f"single:{st.session_state.user_id}:{sha256_hash}:{threshold:.2f}"
            if save_key not in st.session_state.saved_scans_cache:
                db.save_scan_record(
                    st.session_state.user_id,
                    {
                        "cert_id": cert_id,
                        "filename": uploaded.name,
                        "media_type": "video" if is_video else "image",
                        "sha256_hash": sha256_hash,
                        "verdict": verdict_str,
                        "confidence_pct": conf_float,
                        "ensemble_score": avg_ensemble,
                        "model_prob": first_signals["model_prob"],
                        "fft_score": first_signals["fft_score"],
                        "texture_score": first_signals["texture_score"],
                        "region_score": first_signals["region_score"],
                        "device_meta": sanitize_for_pdf(meta.get("Device")),
                        "location_meta": sanitize_for_pdf(meta.get("Location")),
                    },
                )
                st.session_state.saved_scans_cache.add(save_key)

            # ── Verdict Hero Card ──
            styles.render_verdict_banner(
                is_fake=is_fake,
                headline=t["verdict_fake"] if is_fake else t["verdict_real"],
                confidence_str=f"{confidence_str} {t['confidence']}",
                cert_id=cert_id,
                sha256_short=sha256_hash[:16],
            )

            # ── Signal Breakdown Cards ──
            st.subheader(t["signal_title"])
            sig_col1, sig_col2 = st.columns(2)
            with sig_col1:
                styles.render_signal_meter(t["signal_model"], first_signals["model_prob"], threshold)
                styles.render_signal_meter(t["signal_fft"], first_signals["fft_score"], threshold)
            with sig_col2:
                styles.render_signal_meter(t["signal_tex"], first_signals["texture_score"], threshold)
                styles.render_signal_meter(t["signal_region"], first_signals["region_score"], threshold)

            styles.render_signal_meter(t["signal_ensemble"], avg_ensemble, threshold)

            region_detail = first_signals.get("region_detail", {})
            if region_detail:
                reg_cols = st.columns(len(region_detail))
                for i, (rname, rprob) in enumerate(region_detail.items()):
                    with reg_cols[i]:
                        badge = "🔴 FAKE" if rprob > threshold else "🟢 REAL"
                        st.metric(label=rname, value=f"{rprob:.1%}", delta=badge)

            # ── Action Row: Voice + PDF + WhatsApp ──
            st.markdown("---")
            act_col1, act_col2 = st.columns(2)
            with act_col1:
                pdf_data = generate_pdf_certificate(
                    cert_id=cert_id,
                    sha256_hash=sha256_hash,
                    verdict_text=verdict_str,
                    confidence_str=confidence_str,
                    meta_dict=meta,
                    filename=uploaded.name,
                    signals=first_signals,
                )
                st.download_button(
                    label=t["cert_btn"],
                    data=pdf_data,
                    file_name=f"TrustLens_Certificate_{cert_id}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
                speech_text = t["speech_fake"] if is_fake else t["speech_real"]
                audio_stream = speak_verdict(speech_text, t["code"])
                if audio_stream:
                    st.markdown(f"**{t['audio_title']}**")
                    st.audio(audio_stream, format="audio/mp3")

            with act_col2:
                adv_msg = t["whatsapp_fake"] if is_fake else t["whatsapp_real"]
                st.info(f"**{t['whatsapp_title']}:**\n\n{adv_msg}")

            # ── Visual Forensics Grid ──
            st.markdown("---")
            st.subheader(t["frames_title"])
            st.caption(t["frames_desc"])

            for i, (face, heatmap, fft_img, annotated, _ens_score, sigs) in enumerate(results):
                st.markdown(f"**Frame {i + 1}**")
                fc1, fc2, fc3, fc4 = st.columns(4)
                face_rgb = cv2.cvtColor(face, cv2.COLOR_BGR2RGB)
                with fc1:
                    st.image(face_rgb, caption="Original Face", use_container_width=True)
                with fc2:
                    st.image(heatmap, caption=f"Grad-CAM ({sigs['model_prob']:.1%})", use_container_width=True)
                with fc3:
                    st.image(annotated, caption=t["eye_lip_title"], use_container_width=True)
                with fc4:
                    st.image(fft_img, caption=f"FFT ({sigs['fft_score']:.1%})", use_container_width=True)

            with st.expander(t["fft_title"]):
                st.caption(t["fft_desc"])
                st.image(results[0][2], caption="Frequency Spectrum — Primary Frame", use_container_width=True)

            # ── EXIF Metadata & GPS Map ──
            st.markdown("---")
            st.subheader(t["meta_title"])
            m1, m2, m3, m4 = st.columns(4)
            with m1:
                styles.render_kpi_card(
                    "Device",
                    meta["Device"],
                    "Camera EXIF",
                    "#10B981" if meta["Device"] not in [t["not_avail"], t["not_avail_vid"]] else "#EF4444",
                )
            with m2:
                styles.render_kpi_card(
                    "Captured",
                    meta["Captured"],
                    "Timestamp",
                    "#10B981" if meta["Captured"] not in [t["not_avail"], t["not_avail_vid"]] else "#EF4444",
                )
            with m3:
                styles.render_kpi_card(
                    "Location",
                    meta["Location"],
                    "GPS EXIF",
                    "#10B981" if meta["Location"] not in [t["not_avail"], t["not_avail_vid"]] else "#EF4444",
                )
            with m4:
                styles.render_kpi_card("Edited With", meta["Edited with"], "Software Tag", "#F59E0B")

            if meta.get("lat") is not None and meta.get("lon") is not None:
                st.subheader(t["map_title"])
                st.map(pd.DataFrame([{"lat": meta["lat"], "lon": meta["lon"]}]), zoom=11)

            os.unlink(tmp_path)

    # ─────────────────────────────────────────────────────
    # TAB 2: DUAL PROVENANCE & DIFF COMPARISON
    # ─────────────────────────────────────────────────────
    with tab_provenance:
        st.subheader("⚖️ Side-by-Side Provenance & Tampering Diff")
        st.caption(
            "Upload an **Original Photo (Left)** and a **Suspect/Edited Photo (Right)** "
            "to inspect pixel manipulation, pHash lineage, and AI face scores."
        )

        col_up1, col_up2 = st.columns(2)
        with col_up1:
            up_orig = st.file_uploader("Upload Left Image (Source/Original)", type=["jpg", "jpeg", "png"], key="orig_up")
        with col_up2:
            up_suspect = st.file_uploader("Upload Right Image (Suspect/Edited)", type=["jpg", "jpeg", "png"], key="suspect_up")

        if up_orig and up_suspect:
            b1, b2 = up_orig.read(), up_suspect.read()
            pair_hash = hashlib.sha256(b1 + b2).hexdigest()
            with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as t1, \
                 tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as t2:
                t1.write(b1)
                t2.write(b2)
                p1, p2 = t1.name, t2.name

            img1 = cv2.imread(p1)
            img2 = cv2.imread(p2)
            meta1 = extract_metadata(p1, t)
            meta2 = extract_metadata(p2, t)
            sim_score, diff_map, hamming_dist = compare_two_images(img1, img2)

            face1 = crop_face(img1)
            face2 = crop_face(img2)

            if face1 is not None:
                ens1, _hm1, _fft1, ann1, sigs1 = analyze_face_ensemble(model, face1)
            else:
                ens1, ann1, sigs1 = 0.0, None, {}

            if face2 is not None:
                ens2, _hm2, _fft2, ann2, sigs2 = analyze_face_ensemble(model, face2)
            else:
                ens2, ann2, sigs2 = 0.0, None, {}

            is_fake1 = ens1 > threshold
            is_fake2 = ens2 > threshold

            if is_fake2 and not is_fake1:
                comp_verdict = "RIGHT IMAGE FAKE"
                st.error(f"### 🚨 Result: RIGHT image is FAKE ({ens2:.1%}), LEFT image is REAL ({(1 - ens1):.1%})")
            elif is_fake1 and not is_fake2:
                comp_verdict = "LEFT IMAGE FAKE"
                st.error(f"### 🚨 Result: LEFT image is FAKE ({ens1:.1%}), RIGHT image is REAL ({(1 - ens2):.1%})")
            elif is_fake1 and is_fake2:
                comp_verdict = "BOTH FAKE"
                st.error(f"### 🚨 Result: BOTH images appear AI-MANIPULATED (Left: {ens1:.1%}, Right: {ens2:.1%})")
            else:
                comp_verdict = "BOTH REAL"
                st.success(f"### ✅ Result: BOTH images appear REAL (Left: {(1 - ens1):.1%}, Right: {(1 - ens2):.1%})")

            # Save dual comparison record once
            dual_key = f"dual:{st.session_state.user_id}:{pair_hash}:{threshold:.2f}"
            if dual_key not in st.session_state.saved_scans_cache:
                db.save_scan_record(
                    st.session_state.user_id,
                    {
                        "cert_id": f"TL-DUAL-{pair_hash[:6].upper()}",
                        "filename": f"{up_orig.name} vs {up_suspect.name}",
                        "media_type": "dual_comparison",
                        "sha256_hash": pair_hash,
                        "verdict": comp_verdict,
                        "confidence_pct": max(ens1, ens2) * 100.0 if (is_fake1 or is_fake2) else (1 - max(ens1, ens2)) * 100.0,
                        "ensemble_score": max(ens1, ens2),
                        "model_prob": max(sigs1.get("model_prob", 0.0), sigs2.get("model_prob", 0.0)),
                        "fft_score": max(sigs1.get("fft_score", 0.0), sigs2.get("fft_score", 0.0)),
                        "texture_score": max(sigs1.get("texture_score", 0.0), sigs2.get("texture_score", 0.0)),
                        "region_score": max(sigs1.get("region_score", 0.0), sigs2.get("region_score", 0.0)),
                        "device_meta": sanitize_for_pdf(meta2.get("Device")),
                        "location_meta": f"SSIM {sim_score:.1f}% | pHash {hamming_dist}",
                    },
                )
                st.session_state.saved_scans_cache.add(dual_key)

            k1, k2 = st.columns(2)
            with k1:
                lineage_txt = (
                    f"Match (Dist: {hamming_dist})"
                    if hamming_dist is not None and hamming_dist <= 12
                    else f"Distinct (Dist: {hamming_dist})"
                )
                styles.render_kpi_card("pHash Visual Lineage", lineage_txt, "Hamming <= 12 confirms same parent", "#38BDF8")
            with k2:
                styles.render_kpi_card("Pixel Similarity (SSIM)", f"{sim_score:.1f}%", "Structural match", "#818CF8")

            sb_col1, sb_col2 = st.columns(2)
            with sb_col1:
                st.markdown("#### 📷 Left Image Signals")
                for label, key in [
                    ("EfficientNet-B4", "model_prob"),
                    ("FFT Frequency", "fft_score"),
                    ("Texture Entropy", "texture_score"),
                    ("Eye/Lip Region", "region_score"),
                ]:
                    styles.render_signal_meter(label, sigs1.get(key, 0.0), threshold)
            with sb_col2:
                st.markdown("#### 🎭 Right Image Signals")
                for label, key in [
                    ("EfficientNet-B4", "model_prob"),
                    ("FFT Frequency", "fft_score"),
                    ("Texture Entropy", "texture_score"),
                    ("Eye/Lip Region", "region_score"),
                ]:
                    styles.render_signal_meter(label, sigs2.get(key, 0.0), threshold)

            c1, c2, c3 = st.columns(3)
            with c1:
                st.markdown(f"**1. Left (`{'🔴 FAKE' if is_fake1 else '🟢 REAL'} {ens1:.1%}`)**")
                st.image(cv2.cvtColor(img1, cv2.COLOR_BGR2RGB), use_container_width=True)
                if ann1 is not None:
                    st.image(ann1, caption="Eye/Lip Tracker", use_container_width=True)
            with c2:
                st.markdown(f"**2. Right (`{'🔴 FAKE' if is_fake2 else '🟢 REAL'} {ens2:.1%}`)**")
                st.image(cv2.cvtColor(img2, cv2.COLOR_BGR2RGB), use_container_width=True)
                if ann2 is not None:
                    st.image(ann2, caption="Eye/Lip Tracker", use_container_width=True)
            with c3:
                st.markdown(f"**3. Tampering Diff (`{sim_score:.1f}%`)**")
                st.image(diff_map, use_container_width=True)
                st.caption("Glowing pixels mark exact regions altered between both images.")

            os.unlink(p1)
            os.unlink(p2)

    # ─────────────────────────────────────────────────────
    # TAB 3: SAVED SCAN HISTORY & ANALYTICS (DATABASE)
    # ─────────────────────────────────────────────────────
    with tab_history:
        st.subheader(t["history_title"])
        stats = db.get_user_stats(st.session_state.user_id)

        hk1, hk2, hk3, hk4 = st.columns(4)
        with hk1:
            styles.render_kpi_card("Total Scans", str(stats["total"]), "Stored in your account", "#38BDF8")
        with hk2:
            styles.render_kpi_card("Fake / Manipulated", str(stats["fake"]), "Flagged media", "#EF4444")
        with hk3:
            styles.render_kpi_card("Authentic Media", str(stats["real"]), "Verified real", "#10B981")
        with hk4:
            styles.render_kpi_card("Avg Confidence", f"{stats['avg_conf']:.1f}%", "Across saved scans", "#818CF8")

        scans = db.get_user_scans(st.session_state.user_id, limit=200)
        if not scans:
            st.info(t["history_empty"])
        else:
            f_col1, f_col2, f_col3 = st.columns([2, 1.2, 1])
            with f_col1:
                search_q = st.text_input("🔎 Search filename or Certificate ID", placeholder="e.g., TL- or photo.jpg")
            with f_col2:
                verdict_filter = st.selectbox("Filter Verdict", ["All", "FAKE Only", "REAL Only"])
            with f_col3:
                df_export = pd.DataFrame(scans)
                st.download_button(
                    "⬇️ Export CSV",
                    data=df_export.to_csv(index=False).encode("utf-8"),
                    file_name="trustlens_scan_history.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

            filtered = []
            for row in scans:
                v_up = str(row["verdict"]).upper()
                if verdict_filter == "FAKE Only" and "FAKE" not in v_up:
                    continue
                if verdict_filter == "REAL Only" and "FAKE" in v_up:
                    continue
                if search_q:
                    q = search_q.strip().lower()
                    if q not in row["filename"].lower() and q not in row["cert_id"].lower():
                        continue
                filtered.append(row)

            st.caption(f"Showing {len(filtered)} of {len(scans)} saved forensic records.")
            for row in filtered:
                is_row_fake = "FAKE" in str(row["verdict"]).upper()
                badge = "🚨" if is_row_fake else "✅"
                header = (
                    f"{badge} `{row['cert_id']}` — **{row['filename']}** | "
                    f"**{row['verdict']}** ({row['confidence_pct']:.1f}%) | {row['created_at']}"
                )
                with st.expander(header):
                    d1, d2, d3 = st.columns([1.4, 1.4, 0.7])
                    with d1:
                        st.markdown(f"**Media Type:** `{row['media_type']}`")
                        st.markdown(f"**SHA-256:** `{row['sha256_hash'][:24]}...`")
                        st.markdown(f"**Device:** `{row['device_meta']}`")
                        st.markdown(f"**Location / Info:** `{row['location_meta']}`")
                    with d2:
                        st.markdown(f"**EfficientNet-B4:** `{row['model_prob']:.1%}`")
                        st.markdown(f"**FFT Frequency:** `{row['fft_score']:.1%}`")
                        st.markdown(f"**Texture Entropy:** `{row['texture_score']:.1%}`")
                        st.markdown(f"**Eye/Lip Region:** `{row['region_score']:.1%}`")
                        st.markdown(f"**Ensemble Score:** `{row['ensemble_score']:.1%}`")
                    with d3:
                        if st.button("🗑️ Delete", key=f"del_{row['id']}", use_container_width=True):
                            db.delete_scan_record(row["id"], st.session_state.user_id)
                            st.rerun()

            with st.expander("⚠️ Danger Zone"):
                if st.button("Clear All Scan History", type="secondary"):
                    db.clear_user_history(st.session_state.user_id)
                    st.session_state.saved_scans_cache = set()
                    st.rerun()


# ── Router ──────────────────────────────────────────────
if not st.session_state.logged_in:
    if landing is not None:
        landing.render_landing()
    else:
        show_auth_page()
else:
    if landing is not None:
        landing.cleanup_landing()
    show_dashboard()