# Smart Fit — AI Virtual Try-On System
## Step-by-Step Setup Guide

---

## Project Folder Structure

```
mini project sem6/
└── final mini/
    ├── proj/
    │   ├── Female/              ← 3D Avatar (existing, unchanged)
    │   ├── Final Body Cal/      ← Body Shape Calculator (existing)
    │   ├── OF/outfit generator/ ← Outfit Recommender Flask app (existing)
    │   └── Smart Fit/           ← UPGRADED Landing Page ✦
    │       └── index.html
    │
    └── backend/                 ← NEW AI Try-On Backend ✦
        ├── app.py               ← Main Flask server
        ├── requirements.txt
        ├── modules/
        │   ├── pose_detection.py
        │   ├── tryon_engine.py
        │   └── size_recommender.py
        ├── templates/
        │   └── index.html       ← Main AI Try-On UI
        └── static/
            ├── clothing_catalog.json
            ├── uploads/         ← Auto-created
            ├── results/         ← Auto-created
            └── clothing/
                ├── female/      ← Add clothing PNGs here
                └── male/        ← Add clothing PNGs here
```

---

## Prerequisites

| Tool | Minimum Version | Check |
|------|----------------|-------|
| Python | 3.10+ | `python --version` |
| pip   | 23+   | `pip --version` |

---

## Step 1 — Create a Virtual Environment

Open a terminal (PowerShell or CMD) and navigate to the `backend/` folder:

```powershell
cd "c:\Users\Swayam\Downloads\AI Virtual Clothes Try-On\mini project sem6\final mini\backend"
```

Create and activate the virtual environment:

```powershell
python -m venv venv
.\venv\Scripts\activate
```

You should see `(venv)` appear in your terminal prompt.

---

## Step 2 — Install Dependencies

```powershell
pip install -r requirements.txt
```

This installs:
- **Flask 3.0** — Web framework for the API
- **Flask-CORS** — Allows the frontend pages to call the API
- **OpenCV 4.10** — Computer vision for clothing overlay
- **MediaPipe 0.10** — Google's pose detection (33 landmarks)
- **Pillow 10** — Image processing utilities
- **NumPy 1.26** — Array operations for image math

> **Note:** This may take 2–5 minutes on first install (MediaPipe is ~100 MB).

---

## Step 3 — Add Clothing Images (Optional but Recommended)

The app works without local clothing files — it shows catalog thumbnails from Unsplash for browsing. But **actual try-on overlay** needs PNG files with transparent backgrounds.

Place your clothing PNG files in:

```
backend/static/clothing/female/    ← female_top_1.png, female_dress_1.png, etc.
backend/static/clothing/male/      ← male_shirt_1.png, male_bottom_1.png, etc.
```

**File naming must match the IDs in `clothing_catalog.json`.**

> **Tip:** You can get free clothing PNGs with transparent backgrounds from:
> - [remove.bg](https://www.remove.bg/) — remove background from any clothing photo
> - [removebg.adobe.com](https://www.adobe.com/express/feature/image/remove-background) — free Adobe tool

---

## Step 4 — Run the Backend

Make sure the virtual environment is still active, then:

```powershell
python app.py
```

You should see:

```
[INFO] 🚀 AI Virtual Try-On Backend starting on http://localhost:5000
[INFO] 📁 Clothing catalog: ...backend\static\clothing_catalog.json
[INFO] 📂 Upload dir: ...backend\static\uploads
 * Running on http://0.0.0.0:5000
 * Debug mode: on
```

---

## Step 5 — Open the App

Open your browser and go to:

```
http://localhost:5000
```

This opens the **AI Try-On interface** with:
- 👔 Gender toggle (Male / Female)
- 📸 Photo upload + drag & drop
- 🎥 Webcam live try-on
- 🛍️ Clothing catalog grid
- 📏 Size recommender panel
- 💾 Download result button

---

## Step 6 — Open the Landing Page (Optional)

To view the upgraded **Smart Fit landing page**, simply open this file in your browser:

```
mini project sem6/final mini/proj/Smart Fit/index.html
```

All "Launch App" buttons link to `http://localhost:5000` (the running Flask server).

---

## Step 7 — Using the Outfit Recommender (Optional)

The outfit recommender module has its **own separate Flask app** with its own dependencies (TensorFlow). To run it separately:

```powershell
cd "OF\outfit generator"
.\venv\Scripts\activate      # Use the existing venv already there
python app.py                # Runs on http://localhost:5000 by default
```

> **Important:** The outfit generator and the new AI try-on backend both default to port 5000. If you want to run both at the same time, change the outfit generator to a different port: edit the last line of its `app.py` to `app.run(port=5001)`.

---

## Step 8 — Webcam Try-On

1. Click **"📷 Use Webcam"** in the upload panel — OR — switch to **Live Webcam** mode in the left panel
2. Grant camera permission if the browser asks
3. Select a clothing item from the catalog
4. The clothing is overlaid live on each frame
5. Click **Stop** to go back to photo mode

> **Note:** The webcam feed is streamed as MJPEG from the Flask server. You need the backend running (`python app.py`) for this to work.

---

## API Reference

| Method | Route | Description |
|--------|-------|-------------|
| GET  | `/` | Serve the main AI Try-On UI |
| POST | `/api/upload` | Upload person photo → runs pose detection |
| POST | `/api/tryon` | Apply clothing overlay → returns result image |
| GET  | `/api/webcam_feed` | MJPEG stream of real-time try-on |
| POST | `/api/webcam/clothing` | Set clothing for webcam try-on |
| POST | `/api/webcam/stop` | Stop the webcam capture |
| POST | `/api/size` | Recommend size from height + weight |
| GET  | `/api/clothing` | Get clothing catalog (filter by gender/category) |
| POST | `/api/download` | Download last try-on result |

---

## How Each Module Works

### 1. Pose Detection (`modules/pose_detection.py`)
Uses **MediaPipe Pose** (Google's real-time pose estimation). Processes a BGR image and returns 33 body landmark coordinates. Key landmarks used: left/right shoulders (11,12), left/right hips (23,24), and knees (25,26). These define the **target region** where clothing is placed.

### 2. Try-On Engine (`modules/tryon_engine.py`)
Uses **OpenCV**:
- Computes clothing target bounding box from shoulder/hip keypoints
- Adds padding (15% extra width, 10% extra height) for realistic fit
- Loads the clothing PNG (supports transparent alpha channel)
- Resizes clothing to fit the detected region using Lanczos interpolation
- Alpha-blends the clothing onto the person using per-pixel opacity

### 3. Size Recommender (`modules/size_recommender.py`)
Pure Python formula-based:
- Estimates chest/waist/hip circumferences from height + weight using anthropometric regression
- Matches against standard garment sizing charts (separate for male/female)
- Returns size (XS–XXL) + BMI + estimated measurements + a fit note

### 4. Flask Backend (`app.py`)
Unified REST API server. Holds in-memory session state (one user at a time — suitable for demo). Uses Flask-CORS to allow cross-origin requests from the static HTML pages.

### 5. Smart Fit Landing Page (`proj/Smart Fit/index.html`)
Static HTML with CSS animations (no build step). Links all modules together. Open directly in a browser — no server needed for the landing page itself.

---

## Adding Male 3D Support Later

The system is already structured for future male 3D avatar support. When you have male `.glb` models:

1. Place them in `proj/Female/models/` (or a new `proj/Male/models/` folder)
2. Create `proj/Male/index.html` following the same pattern as `proj/Female/index.html`
3. In `backend/templates/index.html`, find the `mode-3d` button and remove the male disable logic:
   ```js
   // Remove this block when male GLB models are ready:
   if (state.gender === 'male') {
     mode3dBtn.classList.add('disabled');
     ...
   }
   ```
4. Update the 3D mode href to point to `../Male/index.html` when gender is male

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `ModuleNotFoundError: No module named 'mediapipe'` | Run `pip install -r requirements.txt` inside the activated venv |
| Webcam not working | Make sure no other app is using the camera; check browser allows `localhost` camera access |
| `Address already in use` (port 5000) | Another app is on port 5000. Change the port in `app.py`: `app.run(port=5001)` |
| Try-on result looks wrong | Use a clear, front-facing, full-body photo in good lighting |
| Clothing not found error | Add PNG files to `static/clothing/female/` or `static/clothing/male/` matching the catalog IDs |

---

## Requirements Summary

```
flask==3.0.3
flask-cors==4.0.1
opencv-python==4.10.0.84
mediapipe==0.10.14
numpy==1.26.4
Pillow==10.3.0
```
