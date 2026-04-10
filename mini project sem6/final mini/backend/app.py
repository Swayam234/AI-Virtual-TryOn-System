"""
app.py — Smart Fit: Unified AI Virtual Try-On Backend (v2)
===========================================================
All modules are now integrated into a single Flask application.

Routes:
  Auth
    POST /api/auth/register   → Create account
    POST /api/auth/login      → Sign in
    POST /api/auth/logout     → Sign out
    GET  /api/auth/me         → Current user info

  Core Try-On
    GET  /                    → Main SPA
    POST /api/upload          → Upload photo + pose detection + skin tone
    POST /api/tryon           → Apply clothing overlay
    GET  /api/webcam_feed     → MJPEG stream
    POST /api/webcam/clothing → Set webcam clothing
    POST /api/webcam/stop     → Stop webcam

  Size & Body
    POST /api/size            → Size + body shape recommendation

  Clothing Catalog
    GET  /api/clothing        → Filtered catalog list

  Outfit Recommender (integrated, no separate server)
    GET  /api/outfit          → Occasion-based outfit recommendations
    GET  /api/occasions       → List of all occasion types

  AI Stylist
    POST /api/stylist         → Text → outfit suggestions

  Favorites
    GET  /api/favorites       → List saved favorites (auth required)
    POST /api/favorites       → Save a favorite (auth required)
    DELETE /api/favorites/<id>→ Remove a favorite (auth required)

  Virtual Closet
    GET  /api/closet          → List user's uploaded items (auth required)
    POST /api/closet/upload   → Upload a personal clothing item (auth required)
    DELETE /api/closet/<id>   → Remove a closet item (auth required)

  Utilities
    POST /api/download        → Download last try-on result
    GET  /static/...          → Static file serving

Run:
    python app.py
    → http://localhost:5000
"""

import os
import io
import json
import base64
import uuid
import logging
from pathlib import Path
from functools import wraps

import cv2
import numpy as np
from flask import (
    Flask, request, jsonify, render_template,
    send_from_directory, Response, send_file, g
)
from flask_cors import CORS
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user
)
from PIL import Image

# ── Local modules ─────────────────────────────────────────────────────────────
from database                  import init_db, get_db
from modules.auth              import UserManager, SmartFitUser
from modules.pose_detection    import PoseDetector
from modules.tryon_engine      import TryOnEngine, WebcamTryOn
from modules.size_recommender  import SizeRecommender
from modules.outfit_recommender import OutfitRecommender
from modules.stylist           import AIStylist
from modules.skin_tone         import SkinToneAnalyzer
from modules.analytics         import record_tryon, get_statistics

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# ── Flask app ─────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "smartfit-dev-secret-change-in-prod")
CORS(app, supports_credentials=True)

# ── Flask-Login ───────────────────────────────────────────────────────────────
login_manager = LoginManager(app)
login_manager.session_protection = "strong"
user_manager  = UserManager()

@login_manager.user_loader
def load_user(user_id):
    return user_manager.get_by_id(int(user_id))

@login_manager.unauthorized_handler
def unauthorized():
    return jsonify({"success": False, "message": "Authentication required."}), 401

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR     = Path(__file__).parent
UPLOAD_DIR   = BASE_DIR / "static" / "uploads"
RESULT_DIR   = BASE_DIR / "static" / "results"
CLOTHING_DIR = BASE_DIR / "static" / "clothing"
CLOSET_DIR   = BASE_DIR / "static" / "closet"
CATALOG_FILE = BASE_DIR / "static" / "clothing_catalog.json"

for d in [UPLOAD_DIR, RESULT_DIR, CLOTHING_DIR / "female",
          CLOTHING_DIR / "male", CLOSET_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ── AI Module instances ───────────────────────────────────────────────────────
pose_detector_static = PoseDetector(static_mode=True,  confidence=0.5)
pose_detector_video  = PoseDetector(static_mode=False, confidence=0.5)
tryon_engine         = TryOnEngine()
size_recommender     = SizeRecommender()
skin_analyzer        = SkinToneAnalyzer()

webcam_instance: WebcamTryOn | None = None

# outfit_recommender and stylist are initialised lazily after catalog is loaded
outfit_recommender: OutfitRecommender | None = None
ai_stylist:         AIStylist         | None = None

# ── Per-request session state (single-user demo; extend with Redis for multi-user) ──
_session = {
    "upload_path" : None,
    "result_path" : None,
    "pose"        : None,
    "skin_tone"   : None,
    "gender"      : "female",
}


# ════════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ════════════════════════════════════════════════════════════════════════════════

def _load_catalog() -> list:
    """Load or auto-generate clothing_catalog.json."""
    try:
        with open(CATALOG_FILE, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        catalog = _build_default_catalog()
        with open(CATALOG_FILE, "w") as f:
            json.dump(catalog, f, indent=2)
        return catalog


def _get_outfit_recommender() -> OutfitRecommender:
    global outfit_recommender
    if outfit_recommender is None:
        outfit_recommender = OutfitRecommender(_load_catalog())
    return outfit_recommender


def _get_stylist() -> AIStylist:
    global ai_stylist
    if ai_stylist is None:
        ai_stylist = AIStylist(_load_catalog())
    return ai_stylist


def _build_default_catalog() -> list:
    female_items = [
        {"id":"female_dress_1.png",  "name":"Floral Summer Dress",   "category":"dress",  "gender":"female","thumbnail":"https://images.unsplash.com/photo-1515372039744-b8f02a3ae446?w=300&q=80","tags":["beach","casual","party"]},
        {"id":"female_dress_2.png",  "name":"Elegant Evening Dress",  "category":"dress",  "gender":"female","thumbnail":"https://images.unsplash.com/photo-1496747611176-843222e1e57c?w=300&q=80","tags":["party","formal","date"]},
        {"id":"female_top_1.png",    "name":"Classic White Blouse",   "category":"top",    "gender":"female","thumbnail":"https://images.unsplash.com/photo-1434389677669-e08b4cac3105?w=300&q=80","tags":["formal","casual","office"]},
        {"id":"female_top_2.png",    "name":"Casual Crop Top",        "category":"top",    "gender":"female","thumbnail":"https://images.unsplash.com/photo-1552902865-b72c031ac5ea?w=300&q=80","tags":["casual","beach","sport"]},
        {"id":"female_top_3.png",    "name":"Floral Blouse",          "category":"top",    "gender":"female","thumbnail":"https://images.unsplash.com/photo-1469334031218-e382a71b716b?w=300&q=80","tags":["casual","date","beach"]},
        {"id":"female_top_4.png",    "name":"Satin Evening Blouse",   "category":"top",    "gender":"female","thumbnail":"https://images.unsplash.com/photo-1434389677669-e08b4cac3105?w=300&q=80","tags":["party","formal","date"]},
        {"id":"female_bottom_1.png", "name":"High-Waist Jeans",       "category":"bottom", "gender":"female","thumbnail":"https://images.unsplash.com/photo-1475178626620-a4d074967452?w=300&q=80","tags":["casual","everyday"]},
        {"id":"female_bottom_2.png", "name":"Midi Skirt",             "category":"bottom", "gender":"female","thumbnail":"https://images.unsplash.com/photo-1583496661160-fb5886a0aaaa?w=300&q=80","tags":["formal","date","casual"]},
        {"id":"female_bottom_3.png", "name":"Flared Skirt",           "category":"bottom", "gender":"female","thumbnail":"https://images.unsplash.com/photo-1561861422-a549073e547a?w=300&q=80","tags":["casual","party","date"]},
        {"id":"female_bottom_4.png", "name":"Linen Shorts",           "category":"bottom", "gender":"female","thumbnail":"https://images.unsplash.com/photo-1547592180-85f173990554?w=300&q=80","tags":["beach","casual","sport"]},
    ]
    male_items = [
        {"id":"male_shirt_1.png",    "name":"Oxford Button-Down",     "category":"top",    "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?w=300&q=80","tags":["formal","office","date"]},
        {"id":"male_shirt_2.png",    "name":"Slim Fit Polo",          "category":"top",    "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1625910513413-d7b28da5ad9c?w=300&q=80","tags":["casual","sport","date"]},
        {"id":"male_shirt_3.png",    "name":"Casual Linen Shirt",     "category":"top",    "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1529374255404-311a2a4f1fd9?w=300&q=80","tags":["casual","beach","date"]},
        {"id":"male_shirt_4.png",    "name":"Graphic Tee",            "category":"top",    "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=300&q=80","tags":["casual","sport","beach"]},
        {"id":"male_shirt_5.png",    "name":"Blazer Sport Coat",      "category":"top",    "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1507679799987-c73779587ccf?w=300&q=80","tags":["formal","party","date"]},
        {"id":"male_bottom_1.png",   "name":"Slim Chinos",            "category":"bottom", "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=300&q=80","tags":["casual","formal","date"]},
        {"id":"male_bottom_2.png",   "name":"Classic Denim Jeans",    "category":"bottom", "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1542272454315-4c01d7abdf4a?w=300&q=80","tags":["casual","everyday"]},
        {"id":"male_bottom_3.png",   "name":"Cargo Pants",            "category":"bottom", "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?w=300&q=80","tags":["casual","sport","outdoor"]},
        {"id":"male_bottom_4.png",   "name":"Beach Shorts",           "category":"bottom", "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1564584217132-2271feaeb3c5?w=300&q=80","tags":["beach","sport","casual"]},
        {"id":"male_jacket_1.png",   "name":"Leather Biker Jacket",   "category":"top",    "gender":"male",  "thumbnail":"https://images.unsplash.com/photo-1551028719-00167b16eac5?w=300&q=80","tags":["party","casual","date"]},
    ]
    return female_items + male_items


# ════════════════════════════════════════════════════════════════════════════════
#  ① SERVE MAIN UI
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/")
def index():
    return render_template("index.html")


# ════════════════════════════════════════════════════════════════════════════════
#  ② AUTH ROUTES
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/auth/register", methods=["POST"])
def api_register():
    """POST { username, email, password } → register new user."""
    data = request.get_json(force=True) or {}
    username = str(data.get("username", "")).strip()
    email    = str(data.get("email",    "")).strip()
    password = str(data.get("password", "")).strip()

    if not username or not email or not password:
        return jsonify({"success": False, "message": "All fields are required."}), 400

    result = user_manager.register(username, email, password)
    if result["success"]:
        login_user(result["user"], remember=True)
        return jsonify({"success": True, "message": result["message"],
                        "user": result["user"].to_dict()})
    return jsonify({"success": False, "message": result["message"]}), 400


@app.route("/api/auth/login", methods=["POST"])
def api_login():
    """POST { username, password } → sign in."""
    data     = request.get_json(force=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", "")).strip()

    if not username or not password:
        return jsonify({"success": False, "message": "Username and password are required."}), 400

    result = user_manager.authenticate(username, password)
    if result["success"]:
        login_user(result["user"], remember=True)
        return jsonify({"success": True, "message": result["message"],
                        "user": result["user"].to_dict()})
    return jsonify({"success": False, "message": result["message"]}), 401


@app.route("/api/auth/logout", methods=["POST"])
def api_logout():
    """Sign out the current user."""
    logout_user()
    return jsonify({"success": True, "message": "Logged out."})


@app.route("/api/auth/me", methods=["GET"])
def api_me():
    """Return current user info (or guest)."""
    if current_user.is_authenticated:
        return jsonify({"logged_in": True, "user": current_user.to_dict()})
    return jsonify({"logged_in": False, "user": None})


# ════════════════════════════════════════════════════════════════════════════════
#  ③ UPLOAD — Photo + Pose + Skin Tone
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/upload", methods=["POST"])
def api_upload():
    """
    POST multipart/form-data with 'photo' field.
    Runs pose detection + skin tone analysis.
    Returns pose landmarks, annotated image, and skin tone palette.
    """
    if "photo" not in request.files:
        return jsonify({"success": False, "message": "No photo file provided."}), 400

    file = request.files["photo"]
    if not file.filename:
        return jsonify({"success": False, "message": "Empty filename."}), 400
    if not file.content_type.startswith("image/"):
        return jsonify({"success": False, "message": "File must be an image."}), 400

    filename  = f"upload_{uuid.uuid4().hex[:8]}.jpg"
    save_path = UPLOAD_DIR / filename
    file.save(str(save_path))
    _session["upload_path"] = str(save_path)

    img_bgr = cv2.imread(str(save_path))
    if img_bgr is None:
        return jsonify({"success": False, "message": "Could not read image file."}), 400

    # Resize if very large
    h, w = img_bgr.shape[:2]
    if max(h, w) > 1024:
        scale   = 1024 / max(h, w)
        img_bgr = cv2.resize(img_bgr, (int(w * scale), int(h * scale)))
        cv2.imwrite(str(save_path), img_bgr)

    # ── Pose detection ────────────────────────────────────────────────────
    pose = pose_detector_static.detect(img_bgr)
    _session["pose"] = pose

    # ── Skin tone analysis ────────────────────────────────────────────────
    skin = skin_analyzer.analyze(img_bgr)
    _session["skin_tone"] = skin

    # ── Encode annotated image ────────────────────────────────────────────
    out_img = pose.get("annotated_image", img_bgr) if pose.get("success") else img_bgr
    _, buf  = cv2.imencode(".jpg", out_img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    b64     = base64.b64encode(buf).decode("utf-8")

    return jsonify({
        "success"             : True,
        "message"             : "Pose detected!" if pose.get("success") else "Uploaded (no pose detected).",
        "annotated_image_b64" : b64,
        "pose_detected"       : pose.get("success", False),
        "shoulder_width_px"   : pose.get("shoulder_width_px", 0),
        "torso_height_px"     : pose.get("torso_height_px",   0),
        "skin_tone"           : {
            "label"  : skin.get("tone_label",  "Unknown"),
            "hex"    : skin.get("tone_hex",    "#c17d48"),
            "palette": skin.get("palette",     []),
            "names"  : skin.get("palette_names", []),
            "tip"    : skin.get("tip",         ""),
        },
    })


# ════════════════════════════════════════════════════════════════════════════════
#  ④ TRY-ON
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/tryon", methods=["POST"])
def api_tryon():
    """POST { clothing_id, gender, category } → overlay clothing onto uploaded photo."""
    data        = request.get_json(force=True) or {}
    clothing_id = str(data.get("clothing_id", ""))
    gender      = str(data.get("gender", "female")).lower()
    category    = str(data.get("category", "top")).lower()

    _session["gender"] = gender

    upload_path = _session.get("upload_path")
    if not upload_path or not os.path.exists(upload_path):
        return jsonify({"success": False, "message": "Please upload a photo first."}), 400

    # Resolve clothing file
    clothing_path = str(CLOTHING_DIR / gender / clothing_id)
    if not os.path.exists(clothing_path):
        pngs = list((CLOTHING_DIR / gender).glob("*.png"))
        if not pngs:
            return jsonify({"success": False,
                            "message": f"Clothing item '{clothing_id}' not found."}), 404
        clothing_path = str(pngs[0])
        log.warning("Clothing %s not found, using fallback %s", clothing_id, clothing_path)

    person_bgr = cv2.imread(upload_path)
    if person_bgr is None:
        return jsonify({"success": False, "message": "Failed to read uploaded photo."}), 500

    pose       = _session.get("pose") or pose_detector_static.detect(person_bgr)
    result_bgr = tryon_engine.apply(person_bgr, pose, clothing_path, category)

    # Record analytics
    record_tryon(clothing_id, category, gender)

    result_filename = f"result_{uuid.uuid4().hex[:8]}.jpg"
    result_path     = RESULT_DIR / result_filename
    cv2.imwrite(str(result_path), result_bgr)
    _session["result_path"] = str(result_path)

    _, buf = cv2.imencode(".jpg", result_bgr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    b64    = base64.b64encode(buf).decode("utf-8")

    return jsonify({
        "success"          : True,
        "message"          : "Try-on complete!",
        "result_image_b64" : b64,
        "result_filename"  : result_filename,
    })


# ════════════════════════════════════════════════════════════════════════════════
#  ⑤ WEBCAM
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/webcam_feed")
def api_webcam_feed():
    global webcam_instance
    if webcam_instance is None or not webcam_instance._running:
        webcam_instance = WebcamTryOn(pose_detector_video, tryon_engine, camera_index=0)
        webcam_instance.start()

    def gen():
        for frame_bytes in webcam_instance.generate_frames():
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
                   + frame_bytes + b"\r\n")

    return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/webcam/clothing", methods=["POST"])
def api_webcam_clothing():
    global webcam_instance
    data        = request.get_json(force=True) or {}
    clothing_id = str(data.get("clothing_id", ""))
    gender      = str(data.get("gender", "female")).lower()
    category    = str(data.get("category", "top")).lower()

    clothing_path = str(CLOTHING_DIR / gender / clothing_id)
    if not os.path.exists(clothing_path):
        return jsonify({"success": False, "message": "Clothing file not found."}), 404
    if webcam_instance:
        webcam_instance.set_clothing(clothing_path, category)
        # Record analytics
        record_tryon(clothing_id, category, gender)
    return jsonify({"success": True})


@app.route("/api/webcam/stop", methods=["POST"])
def api_webcam_stop():
    global webcam_instance
    if webcam_instance:
        webcam_instance.stop()
        webcam_instance = None
    return jsonify({"success": True})


# ════════════════════════════════════════════════════════════════════════════════
#  ⑥ SIZE RECOMMENDER
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/size", methods=["POST"])
def api_size():
    """POST { height_cm, weight_kg, gender } → size + body shape recommendation."""
    data = request.get_json(force=True) or {}
    try:
        height = float(data["height_cm"])
        weight = float(data["weight_kg"])
        gender = str(data.get("gender", "female")).lower()
    except (KeyError, ValueError, TypeError) as e:
        return jsonify({"success": False, "message": f"Invalid input: {e}"}), 400

    result = size_recommender.recommend(height, weight, gender)
    if not result.get("success", True):          # module returns error dict
        return jsonify(result), 400
    result["success"] = True
    return jsonify(result)


# ════════════════════════════════════════════════════════════════════════════════
#  ⑦ CLOTHING CATALOG
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/clothing")
def api_clothing():
    """GET ?gender=female&category=all → filtered clothing list."""
    gender   = request.args.get("gender",   "female").lower()
    category = request.args.get("category", "all").lower()
    catalog  = _load_catalog()
    items    = [
        i for i in catalog
        if i.get("gender") == gender
        and (category == "all" or i.get("category") == category)
    ]
    return jsonify({"success": True, "items": items})


# ════════════════════════════════════════════════════════════════════════════════
#  ⑧ OUTFIT RECOMMENDER (integrated)
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/outfit")
def api_outfit():
    """
    GET ?gender=female&occasion=casual&base_id=female_top_1.png
    Returns scored outfit recommendations with style notes.
    """
    gender   = request.args.get("gender",   "female").lower()
    occasion = request.args.get("occasion", "casual").lower()
    base_id  = request.args.get("base_id",  None)
    count    = int(request.args.get("count", 6))

    rec    = _get_outfit_recommender()
    result = rec.recommend(gender=gender, occasion=occasion,
                           base_item_id=base_id, count=count)
    result["success"] = True
    return jsonify(result)


@app.route("/api/occasions")
def api_occasions():
    """GET → list of all supported occasion strings."""
    rec = _get_outfit_recommender()
    return jsonify({"success": True, "occasions": rec.get_occasions()})


# ════════════════════════════════════════════════════════════════════════════════
#  ⑨ AI STYLIST
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/stylist", methods=["POST"])
def api_stylist():
    """POST { text, gender } → keyword-parsed outfit suggestions."""
    data   = request.get_json(force=True) or {}
    text   = str(data.get("text",   "")).strip()
    gender = str(data.get("gender", "female")).lower()
    count  = int(data.get("count",  4))

    stylist = _get_stylist()
    result  = stylist.suggest(text, gender=gender, count=count)
    result["success"] = True
    return jsonify(result)


# ════════════════════════════════════════════════════════════════════════════════
#  ⑩ FAVORITES  (login required)
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/favorites", methods=["GET"])
@login_required
def api_favorites_get():
    """Return all saved favorites for the current user."""
    db = get_db()
    try:
        rows = db.execute(
            "SELECT id, clothing_id, clothing_name, gender, category, thumbnail, saved_at "
            "FROM favorites WHERE user_id = ? ORDER BY saved_at DESC",
            (current_user.id,)
        ).fetchall()
        favorites = [dict(r) for r in rows]
        return jsonify({"success": True, "favorites": favorites})
    finally:
        db.close()


@app.route("/api/favorites", methods=["POST"])
@login_required
def api_favorites_add():
    """POST { clothing_id, clothing_name, gender, category, thumbnail } → save favorite."""
    data = request.get_json(force=True) or {}
    clothing_id   = str(data.get("clothing_id",   "")).strip()
    clothing_name = str(data.get("clothing_name", "")).strip()
    gender        = str(data.get("gender",  "female")).lower()
    category      = str(data.get("category","top")).lower()
    thumbnail     = str(data.get("thumbnail",""))

    if not clothing_id or not clothing_name:
        return jsonify({"success": False, "message": "clothing_id and clothing_name are required."}), 400

    db = get_db()
    try:
        db.execute(
            "INSERT OR IGNORE INTO favorites "
            "(user_id, clothing_id, clothing_name, gender, category, thumbnail) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (current_user.id, clothing_id, clothing_name, gender, category, thumbnail),
        )
        db.commit()
        return jsonify({"success": True, "message": "Saved to favorites!"})
    except Exception as e:
        log.error("Favorites insert error: %s", e)
        return jsonify({"success": False, "message": "Could not save favorite."}), 500
    finally:
        db.close()


@app.route("/api/favorites/<int:fav_id>", methods=["DELETE"])
@login_required
def api_favorites_delete(fav_id: int):
    """Remove a favorite by its row ID (only if it belongs to the current user)."""
    db = get_db()
    try:
        db.execute(
            "DELETE FROM favorites WHERE id = ? AND user_id = ?",
            (fav_id, current_user.id)
        )
        db.commit()
        return jsonify({"success": True, "message": "Removed from favorites."})
    finally:
        db.close()


# ════════════════════════════════════════════════════════════════════════════════
#  ⑪ VIRTUAL CLOSET  (login required)
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/closet", methods=["GET"])
@login_required
def api_closet_get():
    """List all items in the user's virtual closet."""
    db = get_db()
    try:
        rows = db.execute(
            "SELECT id, filename, label, category, uploaded_at "
            "FROM closet WHERE user_id = ? ORDER BY uploaded_at DESC",
            (current_user.id,)
        ).fetchall()
        items = []
        for r in rows:
            item = dict(r)
            item["thumbnail_url"] = f"/static/closet/{current_user.id}/{r['filename']}"
            items.append(item)
        return jsonify({"success": True, "items": items})
    finally:
        db.close()


@app.route("/api/closet/upload", methods=["POST"])
@login_required
def api_closet_upload():
    """Upload a personal clothing item to the virtual closet."""
    if "photo" not in request.files:
        return jsonify({"success": False, "message": "No photo provided."}), 400

    file     = request.files["photo"]
    label    = request.form.get("label",    "My Item")
    category = request.form.get("category", "top").lower()

    if not file.content_type.startswith("image/"):
        return jsonify({"success": False, "message": "File must be an image."}), 400

    user_closet = CLOSET_DIR / str(current_user.id)
    user_closet.mkdir(parents=True, exist_ok=True)

    filename = f"closet_{uuid.uuid4().hex[:10]}.jpg"
    save_path = user_closet / filename

    # Convert to JPEG regardless of input format
    img = Image.open(file.stream).convert("RGB")
    img.thumbnail((800, 800))
    img.save(str(save_path), "JPEG", quality=85)

    db = get_db()
    try:
        cursor = db.execute(
            "INSERT INTO closet (user_id, filename, label, category) VALUES (?, ?, ?, ?)",
            (current_user.id, filename, label, category)
        )
        db.commit()
        return jsonify({
            "success"      : True,
            "message"      : "Item added to your closet!",
            "id"           : cursor.lastrowid,
            "filename"     : filename,
            "thumbnail_url": f"/static/closet/{current_user.id}/{filename}",
            "label"        : label,
            "category"     : category,
        })
    finally:
        db.close()


@app.route("/api/closet/<int:item_id>", methods=["DELETE"])
@login_required
def api_closet_delete(item_id: int):
    """Delete a closet item (file + DB row)."""
    db = get_db()
    try:
        row = db.execute(
            "SELECT filename FROM closet WHERE id = ? AND user_id = ?",
            (item_id, current_user.id)
        ).fetchone()
        if not row:
            return jsonify({"success": False, "message": "Item not found."}), 404
        filepath = CLOSET_DIR / str(current_user.id) / row["filename"]
        if filepath.exists():
            filepath.unlink()
        db.execute("DELETE FROM closet WHERE id = ?", (item_id,))
        db.commit()
        return jsonify({"success": True, "message": "Item removed from closet."})
    finally:
        db.close()


# ════════════════════════════════════════════════════════════════════════════════
#  ⑫ DOWNLOAD RESULT
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/download", methods=["POST"])
def api_download():
    """Return the last try-on result image as a downloadable file."""
    result_path = _session.get("result_path")
    if not result_path or not os.path.exists(result_path):
        return jsonify({"success": False, "message": "No result image available."}), 400
    filename = Path(result_path).name
    return send_from_directory(
        str(RESULT_DIR), filename,
        as_attachment=True,
        download_name="smartfit_tryon.jpg",
    )


# ════════════════════════════════════════════════════════════════════════════════
#  ⑬ ANALYTICS DASHBOARD
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/api/analytics", methods=["GET"])
def api_analytics():
    """Return aggregated try-on statistics."""
    stats = get_statistics()
    if stats["success"]:
        return jsonify(stats)
    return jsonify({"success": False, "message": "Could not fetch stats"}), 500


# ════════════════════════════════════════════════════════════════════════════════
#  STATIC FILE SERVING
# ════════════════════════════════════════════════════════════════════════════════

@app.route("/static/clothing/<path:filename>")
def serve_clothing(filename):
    return send_from_directory(str(CLOTHING_DIR), filename)


@app.route("/static/results/<filename>")
def serve_result(filename):
    return send_from_directory(str(RESULT_DIR), filename)


@app.route("/static/closet/<path:filename>")
def serve_closet(filename):
    return send_from_directory(str(CLOSET_DIR), filename)


# ════════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    init_db()                        # ensure tables exist on first run
    _load_catalog()                  # warm up catalog + recommenders
    _get_outfit_recommender()
    _get_stylist()

    log.info("🚀 Smart Fit v2 starting at http://localhost:5000")
    log.info("📦 Database: %s", BASE_DIR / 'smartfit.db')
    log.info("📂 Uploads:  %s", UPLOAD_DIR)
    app.run(host="0.0.0.0", port=5000, debug=True, threaded=True)
