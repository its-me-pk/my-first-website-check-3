from flask import Flask, request, jsonify, send_from_directory, send_file, make_response
from flask_cors import CORS
from flask_jwt_extended import create_access_token, JWTManager, jwt_required, get_jwt_identity, current_user
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
import copy
import json
import os
import sqlite3
import time
import uuid


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "database.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
UPLOAD_SUBFOLDERS = {
    "photos": os.path.join(UPLOAD_FOLDER, "photos"),
    "pdfs": os.path.join(UPLOAD_FOLDER, "pdfs"),
    "logos": os.path.join(UPLOAD_FOLDER, "logos"),
    "documents": os.path.join(UPLOAD_FOLDER, "documents"),
    "videos": os.path.join(UPLOAD_FOLDER, "videos"),
    "backups": os.path.join(UPLOAD_FOLDER, "backups"),
}

load_dotenv()

app = Flask(__name__, static_folder=".")
CORS(app)
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 250 * 1024 * 1024
jwt = JWTManager(app)

@jwt.user_lookup_loader
def user_lookup_callback(_jwt_header, jwt_data):
    identity = jwt_data["sub"]
    with get_db() as db:
        row = db.execute("SELECT id, username, role, active FROM users WHERE username = ? AND active = 1", (identity,)).fetchone()
    if row:
        return dict(row)
    return None

for folder in [UPLOAD_FOLDER, *UPLOAD_SUBFOLDERS.values()]:
    os.makedirs(folder, exist_ok=True)

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "svg"}
ALLOWED_PDF_EXTENSIONS = {"pdf"}
ALLOWED_DOC_EXTENSIONS = {"doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt"}
ALLOWED_VIDEO_EXTENSIONS = {"mp4", "webm", "mov", "m4v"}

# Combine them all for allowed extensions
ALLOWED_EXTENSIONS = ALLOWED_IMAGE_EXTENSIONS | ALLOWED_PDF_EXTENSIONS | ALLOWED_DOC_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS

IMAGE_EXTENSIONS = ALLOWED_IMAGE_EXTENSIONS
PDF_EXTENSIONS = ALLOWED_PDF_EXTENSIONS
VIDEO_EXTENSIONS = ALLOWED_VIDEO_EXTENSIONS

# Explicit blocked extensions
BLOCKED_EXTENSIONS = {"exe", "bat", "php", "sh"}

DEFAULT_HEADER_CONTENT = {
    "schoolNameEng": "Eklavya Model Residential School Dediyapada",
    "schoolNameHindi": "एकलव्य मॉडल आवासीय विद्यालय डेडियापाडा",
    "location": "Narmada, Gujarat",
    "locationHindi": "नर्मदा, गुजरात",
    "emrsCode": "0121",
    "cbseDetails": "CBSE Affiliation No. 420006 | CBSE School Code : 12140",
    "cbseDetailsHindi": "सीबीएसई संबद्धता संख्या: 420006 | सीबीएसई स्कूल कोड : 12140",
    "udiseCode": "24200202018",
    "affiliationLine1": "CBSE Affiliation No. 420006 | CBSE School Code : 12140 | UDISE CODE : 24200202018",
    "affiliationLine1Hindi": "सीबीएसई संबद्धता संख्या: 420006 | सीबीएसई स्कूल कोड : 12140 | यू-डाइस कोड : 24200202018",
    "affiliationLine2": "(An Autonomous organisation under Ministry of Tribal Affairs), Government of India",
    "affiliationLine2Hindi": "(जनजातीय कार्य मंत्रालय के अंतर्गत एक स्वायत्त संगठन), भारत सरकार",
    "leftLogoUrl": "",
    "middleLogoUrl": "",
    "rightLogoUrl": "",
}

DEFAULT_MENU_ITEMS = [
    {"label": "Home", "target": "home-initial", "type": "section", "submenus": []},
    {"label": "About Us", "target": "", "type": "section", "submenus": [
        {"label": "About EMRS", "target": "about", "type": "section"},
        {"label": "Vision & Mission", "target": "vision", "type": "section"},
        {"label": "Objective", "target": "Objective", "type": "section"},
        {"label": "Governing Body", "target": "Governing Body", "type": "section"},
        {"label": "Organogram Structure", "target": "organogram", "type": "section"}
    ]},
    {"label": "Administration", "target": "", "type": "section", "submenus": [
        {"label": "EMRS Management Committee", "target": "EMRS Management Committee", "type": "section"},
        {"label": "Staff Details", "target": "Staff Details", "type": "section"},
        {"label": "EMRS Level Committee", "target": "EMRS Level Committee", "type": "section"},
        {"label": "Sanctioned / Filled / Vacant Post", "target": "Teachers Vacancy", "type": "section"},
        {"label": "Staff Vacancy Apply", "target": "Staff Vacancy Apply", "type": "section"},
        {"label": "Successive Principals", "target": "Successive Principals", "type": "section"},
        {"label": "Successive Commissioners", "target": "Successive Commissioners", "type": "section"}
    ]},
    {"label": "Academics", "target": "", "type": "section", "submenus": [
        {"label": "Course and Stream", "target": "courses", "type": "section"},
        {"label": "Time Table", "target": "Time Table", "type": "section"},
        {"label": "Class Teacher and Co-Class Teacher", "target": "Class Teacher", "type": "section"},
        {"label": "Academic Calendar", "target": "calendar", "type": "section"},
        {"label": "Holidays", "target": "Holidays", "type": "section"},
        {"label": "CBSE Mandatory Disclosure", "target": "CBSE Mandatory Disclosure", "type": "section"},
        {"label": "Student Achiever", "target": "Student Achiever", "type": "section"},
        {"label": "Teacher Achiever", "target": "Teacher Achiever", "type": "section"}
    ]},
    {"label": "Admission", "target": "", "type": "section", "submenus": [
        {"label": "Overview", "target": "admission", "type": "section"},
        {"label": "Apply", "target": "Admission Apply", "type": "section"},
        {"label": "Class VI", "target": "Admission Class VI", "type": "section"},
        {"label": "Lateral Admission Class VII to IX", "target": "Lateral Admission", "type": "section"},
        {"label": "Class XI", "target": "Class XI Admission", "type": "section"},
        {"label": "Class Wise Enrolment and Student Vacancy", "target": "Class Wise Enrolment", "type": "section"},
        {"label": "Category Wise Enrolment and Vacancy", "target": "Category Wise Enrolment", "type": "section"}
    ]},
    {"label": "Exam", "target": "", "type": "section", "submenus": [
        {"label": "Exam Schedule", "target": "Exam Schedule", "type": "section"},
        {"label": "Exam Pattern", "target": "Exam Pattern", "type": "section"},
        {"label": "Split Up Syllabus", "target": "Split Up Syllabus", "type": "section"},
        {"label": "Board Result", "target": "Board Result", "type": "section"},
        {"label": "Non Board Result", "target": "Non Board Result", "type": "section"}
    ]},
    {"label": "Notification", "target": "", "type": "section", "submenus": [
        {"label": "Latest Announcements", "target": "notifications", "type": "section"},
        {"label": "NESTS Circulars", "target": "Circulars", "type": "section"},
        {"label": "Useful Links", "target": "Useful Links", "type": "section"},
        {"label": "Archive", "target": "Archive", "type": "section"}
    ]},
    {"label": "Tender", "target": "School Tenders", "type": "section", "submenus": []},
    {"label": "Gallery", "target": "", "type": "section", "submenus": [
        {"label": "Photo Gallery", "target": "Photo Gallery", "type": "section"},
        {"label": "Video Gallery", "target": "Video Gallery", "type": "section"}
    ]},
    {"label": "House System", "target": "", "type": "section", "submenus": [
        {"label": "About House System", "target": "About House System", "type": "section"},
        {"label": "House Masters, Associate House Masters & School Captains", "target": "House Masters", "type": "section"},
        {"label": "Brahmaputra House", "target": "Brahmaputra House", "type": "section"},
        {"label": "Ganga House", "target": "Ganga House", "type": "section"},
        {"label": "Godavari House", "target": "Godavari House", "type": "section"},
        {"label": "Tapi House", "target": "Tapi House", "type": "section"}
    ]},
    {"label": "Login", "target": "", "type": "section", "submenus": [
        {"label": "MIS Login", "target": "https://nests.tribal.gov.in/backend/web/site/login", "type": "link"},
        {"label": "Alumni Login", "target": "https://nests.tribal.gov.in/show_content.php?lang=1&level=1&ls_id=184&lid=90", "type": "link"}
    ]},
    {"label": "Contact Us", "target": "contact", "type": "section", "submenus": [
        {"label": "School", "target": "School Contact", "type": "section"},
        {"label": "Regional Office", "target": "Regional Office Contact", "type": "section"},
        {"label": "NESTS HQ", "target": "NESTS HQ Contact", "type": "section"}
    ]}
]

HOMEPAGE_STATS_KEYS = [
    "statTotalStudents",
    "statBoys",
    "statGirls",
    "statFaculty",
    "statClass10Pass",
    "statClass12SciencePass",
    "statClass12HumanitiesPass",
    "statClass12CommercePass"
]

DEFAULT_HOMEPAGE_STATS = {
    "statTotalStudents": ("450+", "Total Students"),
    "statBoys": ("225+", "Boys"),
    "statGirls": ("225+", "Girls"),
    "statFaculty": ("24+", "Employee"),
    "statClass10Pass": ("100%", "Class 10 Board Result"),
    "statClass12SciencePass": ("--", "Class 12 Science Board Result"),
    "statClass12HumanitiesPass": ("--", "Class 12 Humanities Board Result"),
    "statClass12CommercePass": ("--", "Class 12 Commerce Result"),
}
import re
from urllib.parse import urlparse, parse_qs

def to_youtube_embed_url(raw_url):
    if not raw_url:
        return raw_url
    raw_url = raw_url.strip()
    if "youtube.com/embed/" in raw_url:
        return raw_url
    
    video_id = None
    if "youtu.be/" in raw_url:
        parts = raw_url.split("youtu.be/")
        if len(parts) > 1:
            video_id = parts[1].split("?")[0].split("/")[0]
    elif "youtube.com/watch" in raw_url:
        parsed = urlparse(raw_url)
        qs = parse_qs(parsed.query)
        if "v" in qs:
            video_id = qs["v"][0]
    elif "youtube.com/embed/" in raw_url:
        parts = raw_url.split("youtube.com/embed/")
        if len(parts) > 1:
            video_id = parts[1].split("?")[0].split("/")[0]
    elif "youtube.com/shorts/" in raw_url:
        parts = raw_url.split("youtube.com/shorts/")
        if len(parts) > 1:
            video_id = parts[1].split("?")[0].split("/")[0]
            
    if video_id:
        return f"https://www.youtube.com/embed/{video_id}"
    
    return raw_url

def walk_and_convert_youtube(data):
    if isinstance(data, dict):
        for k, v in list(data.items()):
            if k == "url" and isinstance(v, str) and ("youtube.com" in v or "youtu.be" in v):
                data[k] = to_youtube_embed_url(v)
            else:
                walk_and_convert_youtube(v)
    elif isinstance(data, list):
        for item in data:
            walk_and_convert_youtube(item)

def load_homepage_stats_from_db():
    with get_db() as db:
        rows = db.execute("SELECT stat_key, stat_value, stat_label FROM homepage_stats").fetchall()
    return {row["stat_key"]: (row["stat_value"], row["stat_label"]) for row in rows}

def save_homepage_stats_to_db(text_data):
    if not isinstance(text_data, dict):
        return
    with get_db() as db:
        for key in HOMEPAGE_STATS_KEYS:
            val = text_data.get(key)
            lbl = text_data.get(key + "Label")
            if val is not None or lbl is not None:
                db.execute(
                    "INSERT OR IGNORE INTO homepage_stats (stat_key, stat_value, stat_label) VALUES (?, ?, ?)",
                    (key, val, lbl)
                )
                db.execute(
                    "UPDATE homepage_stats SET stat_value = COALESCE(?, stat_value), stat_label = COALESCE(?, stat_label) WHERE stat_key = ?",
                    (val, lbl, key)
                )
        db.commit()

def load_menu_items_from_db():
    with get_db() as db:
        rows = db.execute("SELECT label, target, payload FROM menu_items ORDER BY sort_order").fetchall()
    if not rows:
        return None
    menus = []
    for row in rows:
        try:
            payload = json.loads(row["payload"]) if row["payload"] else {}
        except Exception:
            payload = {}
        submenus = payload.get("submenus", [])
        m_type = payload.get("type", "section")
        menus.append({
            "label": row["label"],
            "target": row["target"],
            "type": m_type,
            "submenus": submenus
        })
    return menus

def save_menu_items_to_db(menu_items):
    if not isinstance(menu_items, list):
        return
    with get_db() as db:
        db.execute("DELETE FROM menu_items")
        for index, item in enumerate(menu_items):
            payload = json.dumps({
                "type": item.get("type", "section"),
                "submenus": item.get("submenus", [])
            })
            db.execute(
                "INSERT INTO menu_items (label, target, parent_id, sort_order, payload) VALUES (?, ?, ?, ?, ?)",
                (item.get("label"), item.get("target"), None, index, payload)
            )
        db.commit()



def get_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT,
                role TEXT,
                active INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS header_content (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                schoolNameEng TEXT,
                schoolNameHindi TEXT,
                location TEXT,
                locationHindi TEXT,
                affiliationLine1 TEXT,
                affiliationLine1Hindi TEXT,
                affiliationLine2 TEXT,
                affiliationLine2Hindi TEXT,
                leftLogoUrl TEXT,
                middleLogoUrl TEXT,
                rightLogoUrl TEXT,
                emrsCode TEXT,
                cbseDetails TEXT,
                cbseDetailsHindi TEXT,
                udiseCode TEXT
            );

            CREATE TABLE IF NOT EXISTS menu_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                label TEXT,
                target TEXT,
                parent_id INTEGER,
                sort_order INTEGER,
                payload TEXT
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                filename TEXT,
                category TEXT,
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS gallery (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                filename TEXT NOT NULL,
                category TEXT,
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                filename TEXT NOT NULL,
                category TEXT,
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE,
                title TEXT,
                content TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS slider_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                url TEXT NOT NULL,
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS homepage_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                stat_key TEXT UNIQUE,
                stat_value TEXT,
                stat_label TEXT
            );

            CREATE TABLE IF NOT EXISTS videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                url TEXT,
                category TEXT,
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS portal_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                data TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS login_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                role TEXT,
                ip TEXT,
                login_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        for ddl in [
            "ALTER TABLE users ADD COLUMN active INTEGER DEFAULT 1",
            "ALTER TABLE header_content ADD COLUMN emrsCode TEXT",
            "ALTER TABLE header_content ADD COLUMN cbseDetails TEXT",
            "ALTER TABLE header_content ADD COLUMN cbseDetailsHindi TEXT",
            "ALTER TABLE header_content ADD COLUMN udiseCode TEXT",
        ]:
            try:
                db.execute(ddl)
            except sqlite3.OperationalError:
                pass

        db.execute(
            """
            INSERT OR IGNORE INTO header_content (
                id, schoolNameEng, schoolNameHindi, location, locationHindi,
                affiliationLine1, affiliationLine1Hindi, affiliationLine2, affiliationLine2Hindi,
                leftLogoUrl, middleLogoUrl, rightLogoUrl, emrsCode, cbseDetails, cbseDetailsHindi, udiseCode
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                DEFAULT_HEADER_CONTENT["schoolNameEng"],
                DEFAULT_HEADER_CONTENT["schoolNameHindi"],
                DEFAULT_HEADER_CONTENT["location"],
                DEFAULT_HEADER_CONTENT["locationHindi"],
                DEFAULT_HEADER_CONTENT["affiliationLine1"],
                DEFAULT_HEADER_CONTENT["affiliationLine1Hindi"],
                DEFAULT_HEADER_CONTENT["affiliationLine2"],
                DEFAULT_HEADER_CONTENT["affiliationLine2Hindi"],
                DEFAULT_HEADER_CONTENT["leftLogoUrl"],
                DEFAULT_HEADER_CONTENT["middleLogoUrl"],
                DEFAULT_HEADER_CONTENT["rightLogoUrl"],
                DEFAULT_HEADER_CONTENT["emrsCode"],
                DEFAULT_HEADER_CONTENT["cbseDetails"],
                DEFAULT_HEADER_CONTENT["cbseDetailsHindi"],
                DEFAULT_HEADER_CONTENT["udiseCode"],
            ),
        )
        db.execute(
            """
            UPDATE header_content
            SET emrsCode = COALESCE(emrsCode, ?),
                cbseDetails = COALESCE(cbseDetails, ?),
                cbseDetailsHindi = COALESCE(cbseDetailsHindi, ?),
                udiseCode = COALESCE(udiseCode, ?)
            WHERE id = 1
            """,
            (
                DEFAULT_HEADER_CONTENT["emrsCode"],
                DEFAULT_HEADER_CONTENT["cbseDetails"],
                DEFAULT_HEADER_CONTENT["cbseDetailsHindi"],
                DEFAULT_HEADER_CONTENT["udiseCode"],
            ),
        )

        seed_users = [
            ("emrs", "Emrs@2024", "principal"),
            ("admin", "Admin@2024", "admin"),
        ]
        for username, password, role in seed_users:
            db.execute(
                "INSERT OR IGNORE INTO users (username, password, role, active) VALUES (?, ?, ?, 1)",
                (username, generate_password_hash(password, method="pbkdf2:sha256"), role),
            )
        # Ensure the admin user is active in case it was disabled previously
        db.execute("UPDATE users SET active = 1, role = 'admin' WHERE username = 'admin'")
        db.commit()

    # Seed menu_items if empty
    with get_db() as db:
        count_menus = db.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0]
    if count_menus == 0:
        save_menu_items_to_db(DEFAULT_MENU_ITEMS)

    # Seed homepage_stats if empty
    with get_db() as db:
        count_stats = db.execute("SELECT COUNT(*) FROM homepage_stats").fetchone()[0]
    if count_stats == 0:
        with get_db() as db:
            for key, (val, lbl) in DEFAULT_HOMEPAGE_STATS.items():
                db.execute(
                    "INSERT INTO homepage_stats (stat_key, stat_value, stat_label) VALUES (?, ?, ?)",
                    (key, val, lbl)
                )
            db.commit()


def allowed_file(filename):
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    if ext in BLOCKED_EXTENSIONS:
        return False
    return ext in ALLOWED_EXTENSIONS


def file_extension(filename):
    return filename.rsplit(".", 1)[1].lower() if "." in filename else ""


def upload_kind_for(file, requested_kind=""):
    ext = file_extension(file.filename)
    requested_kind = (requested_kind or "").lower()
    if requested_kind == "logo":
        return "logos"
    if requested_kind == "video" or ext in VIDEO_EXTENSIONS:
        return "videos"
    if ext in IMAGE_EXTENSIONS:
        return "photos"
    if ext in PDF_EXTENSIONS:
        return "pdfs"
    return "documents"


def save_uploaded_file(file, prefix="asset", requested_kind=""):
    if not file or file.filename == "":
        raise ValueError("No file selected")
    if not allowed_file(file.filename):
        raise ValueError("File type is not allowed")
    folder_key = upload_kind_for(file, requested_kind)
    safe_name = secure_filename(file.filename)
    filename = f"{prefix}_{int(time.time())}_{uuid.uuid4().hex[:8]}_{safe_name}"
    dest_path = os.path.join(UPLOAD_SUBFOLDERS[folder_key], filename)
    while os.path.exists(dest_path):
        filename = f"{prefix}_{int(time.time())}_{uuid.uuid4().hex[:8]}_{safe_name}"
        dest_path = os.path.join(UPLOAD_SUBFOLDERS[folder_key], filename)
    file.save(dest_path)
    return folder_key, filename


def public_upload_url(folder_key, filename):
    return f"uploads/{folder_key}/{filename}"


def extract_uploads_urls(data):
    urls = set()
    if isinstance(data, str):
        cleaned = data.lstrip("/")
        if cleaned.startswith("uploads/"):
            urls.add(cleaned)
    elif isinstance(data, dict):
        for val in data.values():
            urls.update(extract_uploads_urls(val))
    elif isinstance(data, list):
        for item in data:
            urls.update(extract_uploads_urls(item))
    return urls


def delete_file_from_url(url):
    if not url:
        return
    parts = url.lstrip("/").split("/")
    if len(parts) >= 2 and parts[0] == "uploads":
        folder_key = parts[1]
        if folder_key in UPLOAD_SUBFOLDERS:
            filename = "/".join(parts[2:])
            file_path = os.path.join(UPLOAD_SUBFOLDERS[folder_key], filename)
            real_folder = os.path.realpath(UPLOAD_SUBFOLDERS[folder_key])
            real_file = os.path.realpath(file_path)
            if real_file.startswith(real_folder) and os.path.exists(real_file):
                try:
                    os.remove(real_file)
                    print(f"Deleted physical file: {real_file}")
                except Exception as e:
                    print(f"Failed to delete physical file {real_file}: {e}")
            try:
                with get_db() as db:
                    db.execute("DELETE FROM gallery WHERE filename = ?", (filename,))
                    db.execute("DELETE FROM downloads WHERE filename = ?", (filename,))
                    db.execute("DELETE FROM videos WHERE url = ? OR url LIKE ?", (url, f"%{filename}%"))
                    db.commit()
            except Exception as e:
                print(f"Failed to clean database records for {filename}: {e}")


def clean_orphaned_settings_files(old_settings_str, new_settings_dict):
    try:
        old_data = json.loads(old_settings_str) if old_settings_str else {}
    except Exception:
        old_data = {}
    old_urls = extract_uploads_urls(old_data)
    new_urls = extract_uploads_urls(new_settings_dict)
    deleted_urls = old_urls - new_urls
    for url in deleted_urls:
        delete_file_from_url(url)


def header_row_to_dict(row):
    data = dict(DEFAULT_HEADER_CONTENT)
    if row:
        data.update({key: row[key] or data.get(key, "") for key in row.keys() if key != "id"})
    data["headerHtml"] = ""
    return data


def current_user_role():
    username = get_jwt_identity()
    with get_db() as db:
        row = db.execute("SELECT role FROM users WHERE username = ? AND active = 1", (username,)).fetchone()
    return row["role"] if row else ""


def log_login(username, role, status):
    print(f"Login attempt: {username} ({role}) - {status}")
    if status == "success":
        try:
            ip_addr = request.remote_addr
            with get_db() as db:
                # Dynamically check table columns to support custom schemas
                cursor = db.execute("PRAGMA table_info(login_logs)")
                cols = [row["name"] for row in cursor.fetchall()]
                
                insert_fields = []
                insert_values = []
                
                if "username" in cols:
                    insert_fields.append("username")
                    insert_values.append(username)
                if "role" in cols:
                    insert_fields.append("role")
                    insert_values.append(role)
                if "status" in cols:
                    insert_fields.append("status")
                    insert_values.append(status)
                    
                if "ip" in cols:
                    insert_fields.append("ip")
                    insert_values.append(ip_addr)
                elif "ip_address" in cols:
                    insert_fields.append("ip_address")
                    insert_values.append(ip_addr)
                    
                if "date" in cols:
                    insert_fields.append("date")
                    insert_values.append(time.strftime('%Y-%m-%d %H:%M:%S'))
                elif "login_date" in cols:
                    insert_fields.append("login_date")
                    insert_values.append(time.strftime('%Y-%m-%d %H:%M:%S'))
                elif "logged_at" in cols:
                    insert_fields.append("logged_at")
                    insert_values.append(time.strftime('%Y-%m-%d %H:%M:%S'))
                
                placeholders = ", ".join(["?"] * len(insert_fields))
                fields_str = ", ".join(insert_fields)
                query = f"INSERT INTO login_logs ({fields_str}) VALUES ({placeholders})"
                
                db.execute(query, insert_values)
                db.commit()
        except Exception as e:
            print(f"Error writing to login_logs: {e}")


def require_principal():
    if current_user_role() != "principal":
        return jsonify({"error": "Unauthorized"}), 403
    return None


init_db()


@app.route("/uploads/<path:filename>")
def uploaded_files(filename):
    response = make_response(send_from_directory(UPLOAD_FOLDER, filename))
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


@app.route("/api/upload-file", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"msg": "No file uploaded"}), 400
    file = request.files["file"]
    upload_kind = request.form.get("uploadKind", "")
    category = request.form.get("category", "")
    title = request.form.get("title") or file.filename
    description = request.form.get("description", "")
    try:
        folder_key, filename = save_uploaded_file(file, "asset", upload_kind)
    except ValueError as error:
        return jsonify({"msg": str(error)}), 400

    with get_db() as db:
        if folder_key == "photos":
            db.execute(
                "INSERT INTO gallery (title, description, filename, category) VALUES (?, ?, ?, ?)",
                (title, description, filename, category),
            )
        elif folder_key == "pdfs":
            db.execute(
                "INSERT INTO downloads (title, filename, category) VALUES (?, ?, ?)",
                (title, filename, category),
            )
        db.commit()

    return jsonify({
        "message": "File uploaded successfully",
        "url": public_upload_url(folder_key, filename),
        "name": file.filename,
        "folder": folder_key,
    }), 200


@app.route("/api/login", methods=["POST"])
def login():
    data = request.json or {}
    username = data.get("username", "")
    password = data.get("password", "")
    with get_db() as db:
        user = db.execute("SELECT username, password, role, active FROM users WHERE username = ?", (username,)).fetchone()
    if user and user["active"] and check_password_hash(user["password"], password):
        log_login(username, user["role"], "success")
        access_token = create_access_token(identity=username, additional_claims={"role": user["role"]})
        return jsonify(access_token=access_token, role=user["role"], username=user["username"]), 200
    log_login(username, user["role"] if user else "", "failed")
    return jsonify({"msg": "Bad username or password"}), 401


@app.route("/api/users", methods=["GET"])
@jwt_required()
def list_users():
    if not current_user or current_user.get("role") != "principal":
        return jsonify({"error": "Unauthorized"}), 403
    with get_db() as db:
        rows = db.execute("SELECT id, username, role, active FROM users ORDER BY role, username").fetchall()
    return jsonify([dict(row) for row in rows]), 200


@app.route("/api/users", methods=["POST"])
@jwt_required()
def create_user():
    if not current_user or current_user.get("role") != "principal":
        return jsonify({"error": "Unauthorized"}), 403
    data = request.json or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")
    role = data.get("role", "admin").strip()
    if username == "emrs":
        if role != "principal":
            error = jsonify({"error": "Cannot change principal role"}), 400
            return error
    if role not in {"principal", "admin"}:
        return jsonify({"msg": "Role must be principal or admin"}), 400
    if not username or not password:
        return jsonify({"msg": "Username and password are required"}), 400
    with get_db() as db:
        existing_user = db.execute("SELECT role FROM users WHERE username = ?", (username,)).fetchone()
        if username == "emrs" or (existing_user and existing_user["role"] == "principal"):
            if role != "principal":
                error = jsonify({"error": "Cannot change principal role"}), 400
                return error
        if role == "principal":
            existing = db.execute("SELECT username FROM users WHERE role = 'principal' AND username != ?", (username,)).fetchone()
            if existing:
                return jsonify({"msg": "Only one principal account is allowed"}), 400
        db.execute(
            "INSERT OR REPLACE INTO users (username, password, role, active) VALUES (?, ?, ?, 1)",
            (username, generate_password_hash(password, method="pbkdf2:sha256"), role),
        )
        db.commit()
    return jsonify({"message": "User saved", "username": username, "role": role}), 200


@app.route("/api/users/<username>", methods=["DELETE"])
@jwt_required()
def delete_user(username):
    if not current_user or current_user.get("role") != "principal":
        return jsonify({"error": "Unauthorized"}), 403
    if username == "emrs":
        error = jsonify({"error": "Cannot delete principal account"}), 400
        return error
    with get_db() as db:
        user = db.execute("SELECT role FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            return jsonify({"msg": "User not found"}), 404
        if username == "emrs" or user["role"] == "principal":
            error = jsonify({"error": "Principal account cannot be deleted"}), 400
            return error
        db.execute("DELETE FROM users WHERE username = ?", (username,))
        db.commit()
    return jsonify({"message": "User deleted"}), 200


@app.route("/api/users/<username>/active", methods=["POST"])
@jwt_required()
def set_user_active(username):
    if not current_user or current_user.get("role") != "principal":
        return jsonify({"error": "Unauthorized"}), 403
    data = request.json or {}
    if username == "emrs":
        if not data.get("active", True):
            error = jsonify({"error": "Cannot disable principal account"}), 400
            return error
    with get_db() as db:
        user = db.execute("SELECT role FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            return jsonify({"msg": "User not found"}), 404
        if (username == "emrs" or user["role"] == "principal") and not data.get("active", True):
            error = jsonify({"error": "Principal account cannot be disabled"}), 400
            return error
        db.execute("UPDATE users SET active = ? WHERE username = ?", (1 if data.get("active", True) else 0, username))
        db.commit()
    return jsonify({"message": "User status updated"}), 200


@app.route("/api/users/<username>/reset-password", methods=["POST"])
@jwt_required()
def reset_password(username):
    if not current_user or current_user.get("role") != "principal":
        return jsonify({"error": "Unauthorized"}), 403
    data = request.json or {}
    password = data.get("password", "")
    if not password:
        return jsonify({"msg": "Password is required"}), 400
    with get_db() as db:
        user = db.execute("SELECT role FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            return jsonify({"msg": "User not found"}), 404
        db.execute(
            "UPDATE users SET password = ? WHERE username = ?",
            (generate_password_hash(password, method="pbkdf2:sha256"), username),
        )
        db.commit()
    return jsonify({"message": "Password reset successfully"}), 200


# Dynamic menus load and save functions moved to the top of the file

@app.route("/api/videos", methods=["POST"])
@jwt_required()
def add_video_route():
    data = request.json or {}
    title = data.get("title", "")
    url = data.get("url", "")
    category = data.get("category", "academic-building")
    
    embed_url = to_youtube_embed_url(url)
    with get_db() as db:
        db.execute(
            "INSERT INTO videos (title, url, category) VALUES (?, ?, ?)",
            (title, embed_url, category)
        )
        db.commit()
    return jsonify({"message": "Video added successfully", "url": embed_url}), 200

@app.route("/api/videos", methods=["GET"])
def list_videos_route():
    with get_db() as db:
        rows = db.execute("SELECT id, title, url, category, upload_date FROM videos ORDER BY id DESC").fetchall()
    return jsonify([dict(row) for row in rows]), 200

@app.route("/api/backup/export", methods=["GET"])
@jwt_required()
def export_database():
    if not current_user or current_user.get("role") != "principal":
        return jsonify({"error": "Unauthorized"}), 403
    try:
        return send_file(
            DATABASE_PATH,
            mimetype="application/x-sqlite3",
            as_attachment=True,
            download_name="database.db"
        )
    except Exception as e:
        return jsonify({"error": f"Failed to export backup: {str(e)}"}), 500

@app.route("/api/portal-settings", methods=["GET"])
def get_portal_settings():
    with get_db() as db:
        row_settings = db.execute("SELECT data FROM portal_settings WHERE id = 1").fetchone()
        row_header = db.execute("SELECT * FROM header_content WHERE id = 1").fetchone()
    data = {}
    if row_settings:
        try:
            data = json.loads(row_settings["data"])
        except Exception:
            pass
    if "header" not in data:
        data["header"] = {}
    if "images" not in data:
        data["images"] = {}
    if row_header:
        data["header"].update({
            "schoolNameEng": row_header["schoolNameEng"] or "",
            "schoolNameHindi": row_header["schoolNameHindi"] or "",
            "location": row_header["location"] or "",
            "locationHindi": row_header["locationHindi"] or "",
            "emrsCode": row_header["emrsCode"] or "",
            "cbseDetails": row_header["cbseDetails"] or "",
            "cbseDetailsHindi": row_header["cbseDetailsHindi"] or "",
            "udiseCode": row_header["udiseCode"] or "",
            "affiliationLine2": row_header["affiliationLine2"] or "",
            "affiliationLine2Hindi": row_header["affiliationLine2Hindi"] or "",
        })
        data["images"].update({
            "headerLeftLogo": row_header["leftLogoUrl"] or "",
            "headerExtraLogo": row_header["middleLogoUrl"] or "",
            "headerRightLogo": row_header["rightLogoUrl"] or "",
        })
    db_menus = load_menu_items_from_db()
    if db_menus is not None:
        data["menuItems"] = db_menus
    db_stats = load_homepage_stats_from_db()
    if db_stats:
        if "text" not in data:
            data["text"] = {}
        for key, (val, lbl) in db_stats.items():
            data["text"][key] = val
            data["text"][key + "Label"] = lbl
    return jsonify(data), 200


@app.route("/api/portal-settings", methods=["POST"])
@jwt_required()
def save_portal_settings():
    data = request.json
    if data is None:
        return jsonify({"msg": "No data provided"}), 400
    
    # Auto-convert YouTube URLs to embed format on-the-fly
    walk_and_convert_youtube(data)
    
    # Fetch old settings to clean up deleted/replaced files
    with get_db() as db:
        row_settings = db.execute("SELECT data FROM portal_settings WHERE id = 1").fetchone()
    old_settings_str = row_settings["data"] if row_settings else ""
    clean_orphaned_settings_files(old_settings_str, data)
    
    if "header" in data:
        h = data["header"]
        imgs = data.get("images", {})
        with get_db() as db:
            db.execute(
                """
                UPDATE header_content
                SET schoolNameEng = ?, schoolNameHindi = ?, location = ?, locationHindi = ?,
                    emrsCode = ?, cbseDetails = ?, cbseDetailsHindi = ?, udiseCode = ?,
                    affiliationLine2 = ?, affiliationLine2Hindi = ?,
                    leftLogoUrl = ?, middleLogoUrl = ?, rightLogoUrl = ?
                WHERE id = 1
                """,
                (
                    h.get("schoolNameEng"),
                    h.get("schoolNameHindi"),
                    h.get("location"),
                    h.get("locationHindi"),
                    h.get("emrsCode"),
                    h.get("cbseDetails"),
                    h.get("cbseDetailsHindi"),
                    h.get("udiseCode"),
                    h.get("affiliationLine2"),
                    h.get("affiliationLine2Hindi"),
                    imgs.get("headerLeftLogo"),
                    imgs.get("headerExtraLogo"),
                    imgs.get("headerRightLogo")
                )
            )
            db.commit()
            
    if "menuItems" in data:
        save_menu_items_to_db(data["menuItems"])
    if "text" in data:
        save_homepage_stats_to_db(data["text"])
        
    data_str = json.dumps(data)
    with get_db() as db:
        db.execute("INSERT OR REPLACE INTO portal_settings (id, data) VALUES (1, ?)", (data_str,))
        db.commit()
    return jsonify({"message": "Settings saved successfully"}), 200


@app.route("/api/menu", methods=["POST"])
@jwt_required()
def save_menu():
    data = request.json
    if not isinstance(data, list):
        return jsonify({"msg": "Invalid menu data format"}), 400
    save_menu_items_to_db(data)
    return jsonify({"message": "Menu saved successfully"}), 200


@app.route("/api/dashboard")
@jwt_required()
def dashboard():
    role = current_user_role()
    with get_db() as db:
        photos = db.execute("SELECT COUNT(*) FROM gallery").fetchone()[0]
        pdfs = db.execute("SELECT COUNT(*) FROM downloads").fetchone()[0]
        users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        admins = db.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
        recent_uploads = [dict(row) for row in db.execute(
            "SELECT title, filename, category, upload_date FROM gallery UNION ALL SELECT title, filename, category, upload_date FROM downloads ORDER BY upload_date DESC LIMIT 8"
        ).fetchall()]
    storage_used = 0
    for root, _, files in os.walk(UPLOAD_FOLDER):
        for name in files:
            storage_used += os.path.getsize(os.path.join(root, name))
    
    return jsonify({
        "role": role,
        "totalPhotos": photos,
        "totalPdfs": pdfs,
        "totalUsers": users,
        "totalAdmins": admins,
        "storageUsedBytes": storage_used,
        "recentUploads": recent_uploads,
        "recentLogins": [],
        "assignedSections": []
    }), 200


@app.route("/api/save-header-text", methods=["POST"])
@jwt_required()
def save_header_text():
    data = request.json or {}
    with get_db() as db:
        db.execute(
            """
            UPDATE header_content
            SET schoolNameEng = ?, schoolNameHindi = ?, location = ?, locationHindi = ?,
                emrsCode = ?, cbseDetails = ?, cbseDetailsHindi = ?, udiseCode = ?,
                affiliationLine2 = ?, affiliationLine2Hindi = ?,
                leftLogoUrl = COALESCE(?, leftLogoUrl), middleLogoUrl = COALESCE(?, middleLogoUrl), rightLogoUrl = COALESCE(?, rightLogoUrl)
            WHERE id = 1
            """,
            (
                data.get("schoolNameEng"),
                data.get("schoolNameHindi"),
                data.get("location"),
                data.get("locationHindi"),
                data.get("emrsCode"),
                data.get("cbseDetails"),
                data.get("cbseDetailsHindi"),
                data.get("udiseCode"),
                data.get("affiliationLine2"),
                data.get("affiliationLine2Hindi"),
                data.get("leftLogoUrl"),
                data.get("middleLogoUrl"),
                data.get("rightLogoUrl"),
            ),
        )
        # Keep portal_settings JSON string in sync
        row_settings = db.execute("SELECT data FROM portal_settings WHERE id = 1").fetchone()
        settings = {}
        if row_settings:
            try:
                settings = json.loads(row_settings["data"])
            except Exception:
                pass
        if "header" not in settings:
            settings["header"] = {}
        settings["header"].update({
            "schoolNameEng": data.get("schoolNameEng"),
            "schoolNameHindi": data.get("schoolNameHindi"),
            "location": data.get("location"),
            "locationHindi": data.get("locationHindi"),
            "emrsCode": data.get("emrsCode"),
            "cbseDetails": data.get("cbseDetails"),
            "cbseDetailsHindi": data.get("cbseDetailsHindi"),
            "udiseCode": data.get("udiseCode"),
            "affiliationLine2": data.get("affiliationLine2"),
            "affiliationLine2Hindi": data.get("affiliationLine2Hindi"),
        })
        if "images" not in settings:
            settings["images"] = {}
        if data.get("leftLogoUrl"): settings["images"]["headerLeftLogo"] = data.get("leftLogoUrl")
        if data.get("middleLogoUrl"): settings["images"]["headerExtraLogo"] = data.get("middleLogoUrl")
        if data.get("rightLogoUrl"): settings["images"]["headerRightLogo"] = data.get("rightLogoUrl")
        
        # Physical cleanup of logo files if they were replaced/removed
        clean_orphaned_settings_files(row_settings["data"] if row_settings else "", settings)
        
        db.execute("INSERT OR REPLACE INTO portal_settings (id, data) VALUES (1, ?)", (json.dumps(settings),))
        db.commit()
    return jsonify({"message": "Header text updated successfully!"}), 200


@app.route("/api/upload-logos", methods=["POST"])
@jwt_required()
def upload_logos():
    uploaded_files = {}
    logo_fields = [("leftLogo", "leftLogoUrl", "headerLeftLogo"), ("middleLogo", "middleLogoUrl", "headerExtraLogo"), ("rightLogo", "rightLogoUrl", "headerRightLogo")]
    with get_db() as db:
        row_settings = db.execute("SELECT data FROM portal_settings WHERE id = 1").fetchone()
        settings = {}
        if row_settings:
            try:
                settings = json.loads(row_settings["data"])
            except Exception:
                pass
        if "images" not in settings:
            settings["images"] = {}
            
        for request_key, db_key, settings_key in logo_fields:
            logo = request.files.get(request_key)
            if logo and logo.filename:
                folder_key, filename = save_uploaded_file(logo, request_key, "logo")
                url = public_upload_url(folder_key, filename)
                db.execute(f"UPDATE header_content SET {db_key} = ? WHERE id = 1", (url,))
                settings["images"][settings_key] = url
                uploaded_files[request_key] = url
        
        # Clean up old logos
        clean_orphaned_settings_files(row_settings["data"] if row_settings else "", settings)
        
        db.execute("INSERT OR REPLACE INTO portal_settings (id, data) VALUES (1, ?)", (json.dumps(settings),))
        db.commit()
    return jsonify({"message": "Logos updated successfully!", "urls": uploaded_files}), 200


@app.route("/api/menu", methods=["GET"])
def get_menu():
    db_menus = load_menu_items_from_db()
    if db_menus is None:
        return jsonify([]), 200
    return jsonify(db_menus), 200


@app.route("/api/slider-images", methods=["GET"])
def get_slider_images():
    with get_db() as db:
        rows = db.execute("SELECT url FROM slider_images ORDER BY id").fetchall()
    return jsonify({"images": [row["url"] for row in rows]}), 200


@app.route("/api/get-slider-images", methods=["GET"])
def get_slider_images_alias():
    with get_db() as db:
        rows = db.execute("SELECT url FROM slider_images ORDER BY id").fetchall()
    return jsonify({"images": [row["url"] for row in rows]}), 200


@app.route("/api/upload-slider-image", methods=["POST"])
@jwt_required()
def upload_slider_image():
    with get_db() as db:
        count = db.execute("SELECT COUNT(*) FROM slider_images").fetchone()[0]
    if count >= 16:
        return jsonify({"msg": "Maximum limit of 16 photos reached. Please delete an old photo first."}), 400
    file = request.files.get("file")
    if not file or file.filename == "":
        return jsonify({"msg": "No file selected"}), 400
    try:
        folder_key, filename = save_uploaded_file(file, "slider", "photo")
    except ValueError as error:
        return jsonify({"msg": str(error)}), 400
    full_url = public_upload_url(folder_key, filename)
    with get_db() as db:
        db.execute("INSERT INTO slider_images (filename, url) VALUES (?, ?)", (filename, full_url))
        rows = db.execute("SELECT url FROM slider_images ORDER BY id").fetchall()
        db.commit()
    return jsonify({"message": "Image uploaded!", "url": full_url, "images": [row["url"] for row in rows]}), 200


@app.route("/api/delete-slider-image", methods=["POST"])
@jwt_required()
def delete_slider_image():
    data = request.json or {}
    img_url = data.get("url", "")
    with get_db() as db:
        row = db.execute("SELECT id FROM slider_images WHERE url = ?", (img_url,)).fetchone()
        if not row:
            return jsonify({"msg": "Image not found inside active list"}), 404
        db.execute("DELETE FROM slider_images WHERE url = ?", (img_url,))
        rows = db.execute("SELECT url FROM slider_images ORDER BY id").fetchall()
        db.commit()
    # Delete physical file and clean db tables
    delete_file_from_url(img_url)
    return jsonify({"message": "Image removed successfully!", "images": [r["url"] for r in rows]}), 200


@app.route("/api/header")
def get_header():
    with get_db() as db:
        row = db.execute("SELECT * FROM header_content WHERE id = 1").fetchone()
    return jsonify(header_row_to_dict(row)), 200


@app.route("/api/report-js-error", methods=["POST"])
def report_js_error():
    data = request.json or {}
    print(f"\n[CLIENT JS ERROR] {data.get('msg')} on line {data.get('line')}, col {data.get('col')}")
    if data.get('stack'):
        print(f"Stack trace:\n{data.get('stack')}\n")
    return jsonify({"status": "logged"}), 200


@app.route("/")
def home():
    return send_file("index.html")


@app.route("/api/test-500")
def test_500():
    raise Exception("Triggering test 500 error")


@app.errorhandler(404)
def page_not_found(e):
    return send_file("404.html"), 404


@app.errorhandler(500)
def internal_server_error(e):
    return send_file("500.html"), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(debug=True, port=port)
