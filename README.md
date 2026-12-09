---
title: TrustLens AI Forensics
emoji: 🛡️
colorFrom: blue
colorTo: indigo
sdk: streamlit
sdk_version: "1.39.0"
app_file: app.py
pinned: false
---

# 🛡️ TrustLens — Deepfake & Media Provenance Portal

Multimodal AI forensics platform featuring:
- **Real User Accounts & Authentication** (`PBKDF2-HMAC-SHA256` password hashing)
- **Persistent Scan History Database** (`SQLite` locally, automatic `PostgreSQL` when `DATABASE_URL` is configured)
- **5-Signal Ensemble Deepfake Detection** (EfficientNet-B4 + Grad-CAM + 2D-FFT + Texture Entropy + MediaPipe Eye/Lip Tracking)
- **EXIF & GPS Provenance + Forensic PDF Certificates**
- **Multilingual UI & Voice Narration** (English, हिंदी, मराठी)

## 1. Run Locally
1. Copy `best_model.pth` into this folder (`trustlens/`).
2. Start the app:
   ```bash
   streamlit run app.py
   ```
3. Open the **Create Account** tab to register your first user and sign in.

## 2. Deploy to the Cloud (Recommended: Hugging Face Spaces)
Hugging Face Spaces provides **16 GB RAM free**, which comfortably runs PyTorch + EfficientNet-B4 + MediaPipe (unlike Streamlit Cloud's 1 GB RAM limit).

1. Create a free Space at `huggingface.co/new-space` and select **Streamlit** SDK.
2. Upload all files (`app.py`, `db.py`, `styles.py`, `requirements.txt`, `packages.txt`, `.streamlit/config.toml`, and `best_model.pth`).
3. *(Optional for permanent cloud DB)* Create a free PostgreSQL database at **Neon.tech** or **Supabase**, copy its connection string, and add it in Space **Settings → Variables & Secrets** as:
   - Name: `DATABASE_URL`
   - Value: `postgresql://user:password@host/dbname?sslmode=require`
4. *(Optional if not uploading `best_model.pth` via Git LFS)* Add a secret `MODEL_URL` pointing to a direct download link for `best_model.pth`.

## 3. Alternative: Streamlit Community Cloud
1. Push this folder to a GitHub repository.
2. Go to `share.streamlit.io` → **New app** → select your repo and `app.py`.
3. Add `DATABASE_URL` (and `MODEL_URL` if `best_model.pth` isn't in Git LFS) under **App Settings → Secrets**:
   ```toml
   DATABASE_URL = "postgresql://..."
   MODEL_URL = "https://..."
   ```
