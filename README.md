# SentinelVision — Criminal Face Detection and Tracking System

An enterprise-grade biometric identification, optical CCTV surveillance, and geo-tracking intelligence platform built with **Django**, **`dlib` ResNet-34 128-D facial embeddings**, **OpenCV HOG detection**, and interactive **Leaflet.js + Esri ArcGIS** movement trail mapping.

---

## Interface Screenshots

### Command Center Dashboard
![Command Center Dashboard](imgs/command_center.png)

### Live Optical CCTV Surveillance HUD
![Live Optical CCTV Surveillance HUD](imgs/live_surveillance.png)

### Criminal Dossier Database
![Criminal Dossier Database](imgs/criminal_registry.png)

### Geo-Tracking &amp; Movement Trail Map
![Geo-Tracking & Movement Trail Map](imgs/geo_tracking_map.png)

---

## Core Capabilities

| Module | Description |
| :--- | :--- |
| **Access & Identity Control** | Officer authentication (`jnnce@gmail.com` default admin), `bcrypt` password hashing with automatic legacy-hash upgrade, and admin officer directory management. |
| **Biometric Suspect Registry** | Full dossier lifecycle (`Register`, `Edit`, `Flag Wanted`, `Mark Cleared/Apprehended`, `Delete`) with automatic in-memory 128-D embedding cache invalidation. |
| **Forensic Photo Analysis** | Upload JPG/PNG/HEIC imagery (`/detectImage`) with adjustable match tolerance (`0.35–0.70`), annotated bounding-box captures, confidence scoring, and automatic wanted-sighting logging. |
| **CCTV Video Clip Analysis** | Scan recorded MP4/MOV/AVI clips (`/detectVideo`) at 1 FPS (up to 60 sampled frames), capturing highest-confidence timeline snapshots and logging wanted suspects. |
| **Live Optical Surveillance HUD** | Real-time browser webcam feed (`/live_surveillance`) paired with `/api/scan_frame`, HD-aligned tactical brackets, audible match alerts, 15-second cooldown evidence snapshots, and live GPS + manual GPS override. |
| **Native OpenCV Streamer** | Standalone desktop camera monitor (`/detectWithWebcam` → `run_webcam.py`) sharing Django's recognition and cooldown-throttled logging helpers. |
| **Geo-Tracking & Movement Trails** | Interactive Leaflet.js map backed by keyless **Esri Street Map** & **Esri Satellite Imagery** layers (`/spotted_criminals`), chronological numbered waypoint pins, dashed movement paths, `Locate on Map` focus, Google Maps deep links, status filters (`Wanted` / `Apprehended` / `All`), and CSV export. |

---

## Recognition & Geo-Tracking Pipeline

```text
Camera / Photo / CCTV Clip
   │
   ▼
OpenCV / Pillow (+ HEIC) ──▶ HOG Face Detection ──▶ dlib ResNet-34 (128-D Embedding)
                                                            │
                                                            ▼
                                            Euclidean Distance Match (Cached 60s)
                                                            │
                     ┌──────────────────────────────────────┴──────────────────────────────────────┐
                     ▼                                                                             ▼
         Status == "Wanted"                                                          Annotated Preview / HUD
  (15s Cooldown Check + Snapshot + GPS)                                               (Confidence + Bounding Box)
                     │
                     ▼
   SQLite Sighting Log + Leaflet Trail Map
```

---

## Technology Stack

- **Backend**: Python 3.12, Django 3.2.3, Django REST Framework 3.13.1, WhiteNoise 6.7.0, Gunicorn 21.2.0
- **AI / Computer Vision**: `face_recognition` 1.3.0 (`dlib` ResNet-34 + HOG), OpenCV 4.8, NumPy 1.26, Pillow 10.0, `pillow-heif`, `python_bcrypt`
- **Mapping & Frontend**: Leaflet.js 1.9.4, Esri ArcGIS World Street & World Imagery tiles, Bootstrap 4, DataTables, jQuery
- **Database**: SQLite (`db.sqlite3`, configurable via `DB_PATH`)

---

## Key Routes & APIs

| Endpoint | Purpose |
| :--- | :--- |
| `/` & `/login` | Officer login portal |
| `/success` | Command Center dashboard (KPIs, photo/video scan modals, maintenance) |
| `/add_citizen`, `/view_citizens`, `/edit_citizen/<id>/` | Suspect dossier enrollment, listing, status toggles, and updates |
| `/live_surveillance` & `/api/scan_frame` | Browser CCTV optical surveillance HUD & frame inference API |
| `/detectImage` & `/detectVideo` | Forensic image and recorded CCTV clip analysis |
| `/detectWithWebcam` | Launch standalone native OpenCV camera window |
| `/spotted_criminals` & `/api/detections_map` | Live geo-tracking map, chronological movement tracks, and detection logs |
| `/export_detections` & `/found_thief/<id>/` | CSV intelligence export and suspect apprehension resolution |
| `/view_users` & `/add_user` | Authorized officer provisioning and revocation |

---

## Quick Start (Local)

```bash
# 1. One-time environment setup (creates .venv and installs dependencies)
./setup_local.sh

# 2. Apply migrations, collect static files, and start local server (default port 8010)
./start_local.sh
```

Open **http://127.0.0.1:8010/** in Chrome/Safari and sign in with:
- **Email**: `jnnce@gmail.com`
- **Password**: `admin123`

---

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | Dev fallback | Secret key used in production |
| `DJANGO_DEBUG` | `True` (local) | Set `false` in production |
| `ALLOWED_HOSTS` | `*` | Comma-separated hostnames |
| `DB_PATH` | `db.sqlite3` | Path to SQLite database file |
| `PORT` | `8010` (`start_local.sh`) | HTTP port |

---

## Running Tests & Verification

```bash
source .venv/bin/activate
python manage.py check
python manage.py test facerecognititon --verbosity=2
```

---

## Production Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for Docker (`Dockerfile`), Render (`render.yaml`), and `start.sh` production deployment instructions.

---

## Repository Structure

```text
.
├── project28/                 # Django settings, root URLs, WSGI/ASGI entrypoints
├── facerecognititon/          # Core application (models, views, URLs, tests, templates, static)
├── run_webcam.py              # Native OpenCV surveillance streamer
├── setup_local.sh             # Local .venv & dependency bootstrapper
├── start_local.sh             # Local development server launcher (port 8010)
├── start.sh / Dockerfile      # Container & Render production startup
├── render.yaml                # Render Blueprint deployment spec
├── requirements.txt           # Pinned Python dependencies
├── LICENSE                    # MIT License
├── DEPLOYMENT.md              # Cloud & container deployment guide
├── SentinelVision_Product_Brochure.pdf  # 2-page product overview & screenshots brochure
└── imgs/                      # UI screenshots rendered in documentation
```
