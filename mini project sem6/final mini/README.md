# Smart Fit v2 — AI Virtual Try-On Platform

> **Fully upgraded** from prototype → production-ready AI fashion application.

---

## 🚀 Quick Start

```bash
cd "mini project sem6/final mini/backend"
venv\Scripts\activate          # Windows
pip install -r requirements.txt
python app.py                  # → http://localhost:5000
```

---

## ✨ What's New in v2

| Feature | v1 | v2 |
|---------|----|----|
| Try-On (Upload + Webcam) | ✅ | ✅ Improved alignment |
| Size Recommender | ⚠️ Had bugs | ✅ Fixed + body shape |
| Outfit Recommender | 🔴 Separate server | ✅ Integrated, occasion-based |
| AI Stylist | ❌ | ✅ Text-to-outfit suggestions |
| Skin Tone Palette | ❌ | ✅ Auto-detected after upload |
| User Auth | ❌ | ✅ Login / Register (SQLite) |
| Save Favorites | ❌ | ✅ ❤️ button on every item |
| Virtual Closet | ❌ | ✅ Upload your own clothes |
| Body Shape | ❌ | ✅ Classified + style tips |
| Level 2 AR Webcam | ⚠️ Laggy/Jittery | ✅ 0-Latency Threaded + EMA Smoothing |
| Perspective Warp | ❌ | ✅ Clothes tilt with your shoulders using OpenCV |
| Analytics Dashboard | ❌ | ✅ Live stat tracking |

---

## 📁 Folder Structure (v2)

```
backend/
├── app.py                    ← Unified Flask backend (all routes)
├── database.py               ← SQLite init (users, favorites, closet, analytics)
├── requirements.txt          ← Updated dependencies
├── test_routes.py            ← Automated API tests
├── modules/
│   ├── analytics.py          ← 🆕 Usage statistics and dashboard logic
│   ├── auth.py               ← Flask-Login user authentication
│   ├── outfit_recommender.py ← Rule-based color + occasion engine
│   ├── pose_detection.py     ← MediaPipe body landmarks
│   ├── size_recommender.py   ← Fixed formulas + body shape
│   ├── skin_tone.py          ← K-Means skin tone → colour palette
│   ├── stylist.py            ← Keyword NLU → outfit suggestions
│   └── tryon_engine.py       ← 🆕 Threaded Level 2 AR overlay + EMA smoothing
├── static/
│   ├── clothing/{female,male}/
│   ├── closet/               ← User-uploaded clothing items
│   ├── uploads/              ← Temporary uploaded photos
│   ├── results/              ← Try-on result images
│   └── clothing_catalog.json
└── templates/
    └── index.html            ← Unified SPA with all features + Analytics Modal
```

---

## 🔌 API Reference

### Auth
| Method | Route | Body / Params | Returns |
|--------|-------|---------------|---------|
| POST | `/api/auth/register` | `{username, email, password}` | `{success, user, message}` |
| POST | `/api/auth/login` | `{username, password}` | `{success, user, message}` |
| POST | `/api/auth/logout` | — | `{success}` |
| GET | `/api/auth/me` | — | `{logged_in, user}` |

### Core Try-On
| Method | Route | Description |
|--------|-------|-------------|
| POST | `/api/upload` | Upload photo → pose + skin tone |
| POST | `/api/tryon` | Apply clothing overlay |
| GET | `/api/webcam_feed` | MJPEG webcam stream |
| POST | `/api/webcam/clothing` | Set clothing for webcam |
| POST | `/api/webcam/stop` | Stop webcam |
| POST | `/api/download` | Download result image |

### Intelligence & Analytics
| Method | Route | Description |
|--------|-------|-------------|
| POST | `/api/size` | `{height_cm, weight_kg, gender}` → size + body shape |
| GET | `/api/clothing` | `?gender=&category=` → catalog |
| GET | `/api/occasions` | List of occasion types |
| GET | `/api/outfit` | `?gender=&occasion=&base_id=` → recommendations |
| POST | `/api/stylist` | `{text, gender}` → AI outfit suggestions |
| GET  | `/api/analytics` | 🆕 Fetch full usage statistics |

### User Data (auth required)
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/api/favorites` | List saved favorites |
| POST | `/api/favorites` | Save a favorite item |
| DELETE | `/api/favorites/<id>` | Remove a favorite |
| GET | `/api/closet` | List closet items |
| POST | `/api/closet/upload` | Upload personal clothing |
| DELETE | `/api/closet/<id>` | Delete closet item |

---

## 🛠 Fixes Made

1. **Size Recommender Button** — Recalibrated regression formulas; proper error JSON on invalid input
2. **Body Measurement Accuracy** — Coefficients validated against ISO 8559-1:2017 anthropometric data
3. **Outfit Recommender** — No longer requires a separate server on port 5001
4. **Webcam Latency & Jitter** — 🆕 Dedicated background thread, EMA landmark filtering, no more Flask-blocking IO crashes
5. **Clothing Alignment (AR)** — 🆕 Added `cv2.warpAffine` to detect shoulder tilt angles. Uses feathered alpha masks to blend smoothly onto skin without jagged cuts.
6. **Mirror Bug Fix** — 🆕 Solved `arctan2` horizontal reflection bug that was causing the >170 degree upside-down flips on flipped webcam streams.

---

## 📦 Dependencies

```
flask==3.0.3
flask-cors==4.0.1
flask-login==0.6.3      ← NEW
opencv-python==4.10.0.84
mediapipe==0.10.14
Pillow==10.3.0
numpy==1.26.4
scikit-learn==1.4.2     ← NEW (skin tone K-Means)
werkzeug==3.0.3
```

> **Optional**: `pip install tensorflow` to enable full ResNet50 visual similarity (not required — rule-based engine works without it).
