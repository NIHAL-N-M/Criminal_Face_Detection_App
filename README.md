# Biometric Criminal Identification & Geo-Tracking Intelligence Platform

**A Product of FraudLens Technologies LLP**

An AI-powered biometric identification and geo-tracking surveillance platform built with Django, `dlib` ResNet-34 128-D facial embeddings, OpenCV HOG detection, and interactive Leaflet.js / Esri ArcGIS movement tracking.

---

## Key Capabilities

- **Role-Based Officer Access & Bcrypt Security**: Officer login (`jnnce@gmail.com` default admin), bcrypt password hashing with automatic legacy-hash upgrade, and admin-restricted officer management (`/add_user`, `/view_users`, `/delete_user`).
- **Biometric Suspect Registry**: Register, edit, toggle status (`Wanted` / `Free` / `Found`), and delete dossiers (`/add_citizen`, `/view_citizens`, `/edit_citizen/<id>`, `/delete_citizen/<id>`) with automatic 128-D embedding cache invalidation.
- **Forensic Photo & CCTV Video Analysis**:
  - Photo scanning (`/detectImage`) with bounding-box annotations, confidence scores, and downloadable annotated captures.
  - Multi-frame CCTV video scanning (`/detectVideo`) sampling frames at 1 FPS (up to 60 sampled frames) with inline timeline snapshots and automatic sighting logs.
- **Live Optical Surveillance HUD & Native OpenCV Streamer**:
  - In-browser real-time webcam HUD (`/live_surveillance`, `/api/scan_frame`) with adjustable match tolerance (`0.35–0.70`), optional high-accuracy GPS telemetry, and throttled evidence snapshot logging.
  - Standalone native OpenCV launcher (`/detectWithWebcam` -> `run_webcam.py`) sharing Django's recognition and cooldown logging helpers.
- **Geo-Tracked Movement Trails & CSV Export**:
  - Interactive Leaflet.js map powered by keyless Esri ArcGIS tiles (`/spotted_criminals`, `/api/detections_map`) plotting chronological waypoints per suspect with aggregated duplicate pins and latest-location indicators.
  - One-click CSV intelligence export (`/export_detections`) and instant dossier resolution (`/found_thief/<id>`).

---

## Technology Stack

- **Backend**: Python 3.12, Django 3.2.3, Django REST Framework 3.13.1, WhiteNoise 6.7.0, Gunicorn 21.2.0
- **AI / Computer Vision**: `face_recognition` 1.3.0 (`dlib` ResNet-34 128-D embeddings + HOG detector), OpenCV 4.8, NumPy 1.26, Pillow 10.0, `pillow-heif`
- **Mapping & UI**: Leaflet.js, Esri ArcGIS world imagery/street tiles, Bootstrap 4, jQuery
- **Database**: SQLite (`db.sqlite3`, configurable via `DB_PATH`)

---

## Quick Start (Local)

```bash
# 1. One-time environment setup (creates .venv and installs dependencies)
./setup_local.sh

# 2. Run migrations, collect static files, and start local server (default port 8010)
./start_local.sh
```

Open **http://127.0.0.1:8010/** and log in with the default admin credentials printed by `start_local.sh`.

---

## Running Tests & Verification

```bash
source .venv/bin/activate
python manage.py check
python manage.py test facerecognititon --verbosity=2
```

---

## Production Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for Docker, Render (`render.yaml`), and `start.sh` production instructions.

---

## Project Structure

```text
.
├── project28/                 # Django settings, root URLs, WSGI/ASGI entrypoints
├── facerecognititon/          # Core application (models, views, URLs, tests, templates, static)
├── run_webcam.py              # Native OpenCV surveillance process
├── setup_local.sh             # Local .venv & dependency bootstrapper
├── start_local.sh             # Local development server launcher (port 8010)
├── start.sh / Dockerfile      # Container & Render production startup
├── render.yaml                # Render Blueprint deployment spec
├── requirements.txt           # Pinned Python dependencies
├── DEPLOYMENT.md              # Cloud & container deployment guide
├── FraudLens_Biometric_Surveillance_Brochure.pdf
└── FraudLens_Investor_Pitch_Deck.pptx
```
