from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
import base64
import hashlib
import hmac
import json
import mimetypes
import os
import random
import re
import secrets
import smtplib
try:
    import sqlite3
except ImportError:
    import pysqlite3 as sqlite3
import threading
import urllib.parse
import urllib.request
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

try:
    from backend.pdf_report import build_safe_pdf_filename, generate_exam_result_pdf
    from backend.ai_advisor import build_initial_greeting, is_gemini_configured, run_advisor_turn
    from backend.web_push import is_within_tr_notification_window, resolve_vapid_keys, send_web_push_message
    from backend.firestore_sync import get_sync_status, restore_sqlite_from_firestore, sync_sqlite_to_firestore
except ImportError:
    from pdf_report import build_safe_pdf_filename, generate_exam_result_pdf
    from ai_advisor import build_initial_greeting, is_gemini_configured, run_advisor_turn
    from web_push import is_within_tr_notification_window, resolve_vapid_keys, send_web_push_message
    from firestore_sync import get_sync_status, restore_sqlite_from_firestore, sync_sqlite_to_firestore

mimetypes.add_type("application/manifest+json", ".webmanifest")

BASE_DIR = Path(__file__).parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"


def load_dotenv_file(env_path: Path) -> None:
    """Harici paket gerektirmeden backend/.env dosyasını yükler."""
    if not env_path.exists():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


load_dotenv_file(BASE_DIR / ".env")

# Neş'eli Matematik FastAPI Uygulaması
app = FastAPI(title="Neş'eli Matematik API", version="2.7")

# CORS Ayarları (allow_origins=["*"] kullanıldığında allow_credentials=False olmalı)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_SYNC_SKIP_PATHS = {"/translate-questions/", "/translate-texts/", "/check-answer/"}


@app.middleware("http")
async def _firestore_persistence_middleware(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    is_oauth_callback = path.startswith("/auth/") and path.endswith("/callback")
    if (
        (request.method in ("POST", "PUT", "PATCH", "DELETE") or is_oauth_callback)
        and response.status_code < 500
        and path not in _SYNC_SKIP_PATHS
    ):
        sync_sqlite_to_firestore(DB_PATH)
    return response


QUESTIONS_PATH = BASE_DIR / "questions.json"


def _resolve_db_path() -> Path:
    custom = os.getenv("NES_DB_PATH", "").strip()
    if custom:
        return Path(custom)
    if os.getenv("K_SERVICE") or not os.access(BASE_DIR, os.W_OK):
        return Path("/tmp/neseli_users.db")
    return BASE_DIR / "users.db"


DB_PATH = _resolve_db_path()

LETTERS = ["A", "B", "C", "D", "E"]
SESSION_DAYS = 14

GOOGLE_LANG_MAP = {
    "en": "en",
    "de": "de",
    "ar": "ar",
    "zh": "zh-CN",
    "ku": "ku",
}
MYMEMORY_LANG_MAP = {
    "en": "en",
    "de": "de",
    "ar": "ar",
    "zh": "zh",
    "ku": "kmr",
}
SUPPORTED_LANGS = {"tr", *GOOGLE_LANG_MAP.keys()}
WORD_RE = re.compile(r"[a-zA-ZçğıöşüÇĞİÖŞÜ]{2,}")


def get_level_rules(level: str) -> Dict[str, int]:
    low = (level or "").strip().lower()
    if "ilkokul_" in low:
        return {"option_count": 3, "penalty_divisor": 0}
    if "ortaokul_" in low:
        return {"option_count": 4, "penalty_divisor": 3}
    return {"option_count": 5, "penalty_divisor": 4}


def compute_net_score(correct_count: int, wrong_count: int, penalty_divisor: int) -> float:
    penalty = (wrong_count / penalty_divisor) if penalty_divisor > 0 else 0.0
    val = round(float(correct_count) - penalty, 2)
    return 0.0 if abs(val) < 1e-9 else val


def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db_connection() as conn:
        # Mevcut users tablosunu koru (gerekirse oluştur)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
            """
        )
        # Mevcut users tablosuna OAuth sütunlarını güvenle ekle
        cols = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "provider" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN provider TEXT DEFAULT 'email'")
        if "provider_sub" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN provider_sub TEXT")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS oauth_states (
                state TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                expires_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS exam_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                level TEXT NOT NULL,
                correct_count INTEGER NOT NULL,
                wrong_count INTEGER NOT NULL,
                blank_count INTEGER NOT NULL,
                net_score REAL NOT NULL,
                score_pct INTEGER NOT NULL,
                group_name TEXT NOT NULL,
                duration_sec INTEGER DEFAULT 0,
                completed_at TEXT NOT NULL,
                UNIQUE(user_id, level),
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT NOT NULL,
                support TEXT NOT NULL,
                level TEXT NOT NULL,
                score INTEGER,
                group_name TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS translation_cache (
                source_text TEXT NOT NULL,
                target_lang TEXT NOT NULL,
                translated_text TEXT NOT NULL,
                PRIMARY KEY (source_text, target_lang)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS student_notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                email TEXT,
                period_key TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'in_app',
                status TEXT NOT NULL DEFAULT 'sent',
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS written_exam_subscribers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                email TEXT NOT NULL UNIQUE,
                grade TEXT,
                subscribed_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS exam_reports (
                token TEXT PRIMARY KEY,
                registration_id INTEGER,
                filename TEXT NOT NULL,
                pdf_bytes BLOB NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS advisor_sessions (
                session_id TEXT PRIMARY KEY,
                registration_id INTEGER,
                student_name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                level TEXT,
                level_label TEXT,
                group_name TEXT,
                score_pct INTEGER,
                pdf_url TEXT,
                pdf_token TEXT,
                stage TEXT NOT NULL DEFAULT 'QUALIFYING',
                slots_json TEXT,
                messages_json TEXT,
                exam_context_json TEXT,
                handoff_summary TEXT,
                consent_given INTEGER NOT NULL DEFAULT 1,
                handoff_notified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS push_subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                endpoint TEXT NOT NULL UNIQUE,
                p256dh TEXT NOT NULL,
                auth TEXT NOT NULL,
                user_agent TEXT,
                lang TEXT NOT NULL DEFAULT 'tr',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_entitlements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                sku TEXT NOT NULL,
                provider TEXT NOT NULL DEFAULT 'google_play',
                purchase_token TEXT UNIQUE,
                status TEXT NOT NULL DEFAULT 'active',
                expires_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS promo_codes (
                code TEXT PRIMARY KEY,
                sku TEXT NOT NULL DEFAULT 'neseli_pro_monthly',
                days INTEGER NOT NULL DEFAULT 30,
                max_uses INTEGER NOT NULL DEFAULT 1,
                used_count INTEGER NOT NULL DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS organizations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                segment TEXT NOT NULL DEFAULT 'okul',
                contact_name TEXT,
                contact_email TEXT,
                contact_phone TEXT,
                pdf_brand_title TEXT,
                student_limit INTEGER NOT NULL DEFAULT 100,
                expires_at TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                portal_key TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        org_cols = {row[1] for row in conn.execute("PRAGMA table_info(organizations)").fetchall()}
        if "portal_key" not in org_cols:
            conn.execute("ALTER TABLE organizations ADD COLUMN portal_key TEXT")
        for missing_pk in conn.execute(
            "SELECT id FROM organizations WHERE portal_key IS NULL OR TRIM(portal_key) = ''"
        ).fetchall():
            conn.execute(
                "UPDATE organizations SET portal_key = ? WHERE id = ?",
                (f"YETKI-{secrets.token_hex(5).upper()}", missing_pk[0]),
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS corporate_inquiries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_name TEXT NOT NULL,
                segment TEXT NOT NULL,
                contact_name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT NOT NULL,
                student_count INTEGER DEFAULT 50,
                package_interest TEXT,
                notes TEXT,
                demo_code TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS org_exam_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_code TEXT NOT NULL,
                student_name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                level TEXT NOT NULL,
                level_label TEXT,
                group_name TEXT,
                score_pct INTEGER,
                net_score REAL,
                correct_count INTEGER,
                wrong_count INTEGER,
                blank_count INTEGER,
                pdf_url TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        org_res_cols = {row[1] for row in conn.execute("PRAGMA table_info(org_exam_results)").fetchall()}
        if "email" not in org_res_cols:
            conn.execute("ALTER TABLE org_exam_results ADD COLUMN email TEXT")
        if "phone" not in org_res_cols:
            conn.execute("ALTER TABLE org_exam_results ADD COLUMN phone TEXT")

        reg_cols = {row[1] for row in conn.execute("PRAGMA table_info(registrations)").fetchall()}
        if "org_code" not in reg_cols:
            conn.execute("ALTER TABLE registrations ADD COLUMN org_code TEXT NOT NULL DEFAULT ''")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS level_cohorts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_code TEXT NOT NULL DEFAULT '',
                level TEXT NOT NULL,
                group_key TEXT NOT NULL,
                group_name TEXT NOT NULL,
                cohort_number INTEGER NOT NULL DEFAULT 1,
                capacity INTEGER NOT NULL DEFAULT 12,
                member_count INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL,
                UNIQUE(org_code, level, group_key, cohort_number)
            )
            """
        )
        lc_cols = {row[1] for row in conn.execute("PRAGMA table_info(level_cohorts)").fetchall()}
        if "org_code" not in lc_cols:
            conn.execute("ALTER TABLE level_cohorts RENAME TO level_cohorts_legacy")
            conn.execute(
                """
                CREATE TABLE level_cohorts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    org_code TEXT NOT NULL DEFAULT '',
                    level TEXT NOT NULL,
                    group_key TEXT NOT NULL,
                    group_name TEXT NOT NULL,
                    cohort_number INTEGER NOT NULL DEFAULT 1,
                    capacity INTEGER NOT NULL DEFAULT 12,
                    member_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL,
                    UNIQUE(org_code, level, group_key, cohort_number)
                )
                """
            )
            conn.execute(
                """
                INSERT INTO level_cohorts (id, org_code, level, group_key, group_name, cohort_number, capacity, member_count, status, created_at)
                SELECT id, '', level, group_key, group_name, cohort_number, capacity, member_count, status, created_at
                FROM level_cohorts_legacy
                """
            )
            conn.execute("DROP TABLE level_cohorts_legacy")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cohort_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cohort_id INTEGER NOT NULL,
                member_key TEXT NOT NULL,
                student_name TEXT,
                email TEXT,
                phone TEXT,
                score_pct INTEGER DEFAULT 0,
                net_score REAL DEFAULT 0,
                joined_at TEXT NOT NULL,
                UNIQUE(cohort_id, member_key),
                FOREIGN KEY (cohort_id) REFERENCES level_cohorts (id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS lesson_package_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_code TEXT NOT NULL DEFAULT '',
                cohort_id INTEGER,
                cohort_label TEXT,
                level TEXT NOT NULL,
                level_label TEXT,
                group_key TEXT NOT NULL,
                group_name TEXT NOT NULL,
                package_format TEXT NOT NULL,
                group_size INTEGER NOT NULL,
                total_hours INTEGER NOT NULL,
                weekly_hours INTEGER NOT NULL DEFAULT 4,
                duration_weeks INTEGER NOT NULL,
                student_name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT NOT NULL,
                score_pct INTEGER DEFAULT 0,
                net_score REAL DEFAULT 0,
                notes TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
            """
        )
        lpr_cols = {row[1] for row in conn.execute("PRAGMA table_info(lesson_package_requests)").fetchall()}
        if "org_code" not in lpr_cols:
            conn.execute("ALTER TABLE lesson_package_requests ADD COLUMN org_code TEXT NOT NULL DEFAULT ''")
        conn.commit()


restore_sqlite_from_firestore(DB_PATH)
init_db()


# === Parola ve Oturum Güvenliği ===
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, dk_hex = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(user_id: int) -> str:
    raw_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=SESSION_DAYS)
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (hash_token(raw_token), user_id, now.isoformat(), expires.isoformat()),
        )
        conn.commit()
    return raw_token


def get_optional_user(authorization: Optional[str] = Header(default=None)) -> Optional[dict]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        return None
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.name, u.email, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (hash_token(token),),
        ).fetchone()
    if not row:
        return None
    try:
        exp = datetime.fromisoformat(row["expires_at"])
        if exp < datetime.now(timezone.utc):
            return None
    except Exception:
        return None
    return {"id": row["id"], "name": row["name"], "email": row["email"]}


def require_user(user: Optional[dict] = Depends(get_optional_user)) -> dict:
    if not user:
        raise HTTPException(status_code=401, detail="Bu işlem için giriş yapmanız gerekiyor.")
    return user


def get_user_attempts(user_id: int) -> List[dict]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT level, correct_count, wrong_count, blank_count, net_score,
                   score_pct, group_name, duration_sec, completed_at
            FROM exam_attempts
            WHERE user_id = ?
            ORDER BY completed_at DESC
            """,
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def has_attempted_level(user_id: int, level: str) -> Optional[dict]:
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT level, correct_count, wrong_count, blank_count, net_score,
                   score_pct, group_name, duration_sec, completed_at
            FROM exam_attempts
            WHERE user_id = ? AND level = ?
            """,
            (user_id, level),
        ).fetchone()
    return dict(row) if row else None


# === Modeller ===
class AuthRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=4, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)


class AuthLoginRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class ExamAttemptRequest(BaseModel):
    level: str = Field(..., min_length=1, max_length=60)
    correct_count: int = Field(..., ge=0)
    wrong_count: int = Field(..., ge=0)
    blank_count: int = Field(..., ge=0)
    net_score: float = Field(..., ge=-200, le=500)
    score_pct: int = Field(..., ge=0, le=100)
    group_name: str = Field(..., min_length=1, max_length=80)
    duration_sec: int = Field(default=0, ge=0)


class AnswerRequest(BaseModel):
    question: str
    answer: str


class ExamReportAnswerItem(BaseModel):
    question: str = Field(default="", max_length=1000)
    question_tr: Optional[str] = Field(default=None, max_length=1000)
    difficulty: Optional[str] = Field(default="orta", max_length=20)
    chosen_letter: Optional[str] = Field(default="-", max_length=8)
    chosen_text: Optional[str] = Field(default="", max_length=300)
    correct_letter: Optional[str] = Field(default="", max_length=8)
    correct_answer: Optional[str] = Field(default="", max_length=300)
    correct_answer_tr: Optional[str] = Field(default=None, max_length=300)
    status: str = Field(default="blank", max_length=16)
    scratch_note: Optional[str] = Field(default="", max_length=400)


class ExamReportPayload(BaseModel):
    level_label: Optional[str] = Field(default=None, max_length=100)
    correct_count: int = Field(default=0, ge=0, le=500)
    wrong_count: int = Field(default=0, ge=0, le=500)
    blank_count: int = Field(default=0, ge=0, le=500)
    total_questions: int = Field(default=0, ge=0, le=500)
    net_score: Optional[float] = Field(default=None)
    penalty_divisor: int = Field(default=0, ge=0, le=10)
    duration_sec: int = Field(default=0, ge=0, le=86400)
    lang: Optional[str] = Field(default="tr", max_length=10)
    difficulty_stats: Optional[Dict[str, Dict[str, int]]] = None
    advice: Optional[List[str]] = None
    answers: Optional[List[ExamReportAnswerItem]] = None


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=160)
    phone: str = Field(..., min_length=7, max_length=40)
    support: str = Field(..., min_length=1, max_length=40)
    level: str = Field(..., min_length=1, max_length=60)
    score: Optional[int] = Field(default=None, ge=0, le=100)
    group_name: Optional[str] = Field(default=None, max_length=80)
    consent_given: bool = Field(default=True)
    use_ai_advisor: bool = Field(default=True)
    org_code: Optional[str] = Field(default=None, max_length=40)
    exam_report: Optional[ExamReportPayload] = None


class AdvisorChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., min_length=1, max_length=1500)


class AdvisorChatRequest(BaseModel):
    session_id: str = Field(..., min_length=4, max_length=80)
    message: str = Field(..., min_length=1, max_length=1200)
    exam_context: Optional[Dict[str, Any]] = None
    history: Optional[List[AdvisorChatMessage]] = None
    slots: Optional[Dict[str, Any]] = None
    pdf_url: Optional[str] = Field(default="", max_length=1600)
    pdf_token: Optional[str] = Field(default="", max_length=1500)
    student_email: Optional[str] = Field(default="", max_length=160)
    student_phone: Optional[str] = Field(default="", max_length=40)
    lang: Optional[str] = Field(default="tr", max_length=10)


class QuestionItem(BaseModel):
    question_tr: str
    answer_tr: str
    options_tr: Optional[List[str]] = None
    answer_key: Optional[str] = None
    option_count: Optional[int] = None
    penalty_divisor: Optional[int] = None
    difficulty: Optional[str] = None


class TranslateQuestionsRequest(BaseModel):
    target_lang: str
    questions: List[QuestionItem]


class TranslateTextsRequest(BaseModel):
    target_lang: str = Field(default="tr", max_length=12)
    texts: List[str] = Field(default_factory=list, max_length=180)


# === OAuth 2.0 Yapılandırma & Yardımcılar ===
def _request_origin(request: Optional[Request]) -> Optional[str]:
    if not request:
        return None
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc).split(",")[0].strip()
    if host:
        return f"{proto}://{host}".rstrip("/")
    return None


def get_frontend_url(request: Optional[Request] = None) -> str:
    env_url = os.getenv("FRONTEND_URL")
    if env_url:
        return env_url.rstrip("/")
    return (_request_origin(request) or "http://127.0.0.1:5501").rstrip("/")


def get_backend_url(request: Optional[Request] = None) -> str:
    env_url = os.getenv("BACKEND_URL")
    if env_url:
        return env_url.rstrip("/")
    return (_request_origin(request) or "http://127.0.0.1:8000").rstrip("/")


def _create_oauth_state(provider: str) -> str:
    state = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(minutes=10)
    with get_db_connection() as conn:
        conn.execute(
            "DELETE FROM oauth_states WHERE expires_at < ?",
            (datetime.now(timezone.utc).isoformat(),),
        )
        conn.execute(
            "INSERT INTO oauth_states (state, provider, expires_at) VALUES (?, ?, ?)",
            (state, provider, expires.isoformat()),
        )
        conn.commit()
    return state


def _consume_oauth_state(state: str, provider: str) -> bool:
    if not state:
        return False
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT provider, expires_at FROM oauth_states WHERE state = ?",
            (state,),
        ).fetchone()
        conn.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
        conn.commit()
    if not row or row["provider"] != provider:
        return False
    try:
        return datetime.fromisoformat(row["expires_at"]) >= datetime.now(timezone.utc)
    except Exception:
        return False


def _upsert_oauth_user(provider: str, provider_sub: str, email: str, name: str) -> int:
    clean_email = email.strip().lower()
    clean_name = (name or clean_email.split("@")[0]).strip()
    with get_db_connection() as conn:
        row = conn.execute("SELECT id FROM users WHERE LOWER(email) = ?", (clean_email,)).fetchone()
        if row:
            conn.execute(
                "UPDATE users SET provider = ?, provider_sub = ? WHERE id = ?",
                (provider, provider_sub, row["id"]),
            )
            conn.commit()
            return row["id"]
        # Sosyal medya hesabına rastgele kırılamaz şifre hash'i ata
        dummy_hash = hash_password(secrets.token_urlsafe(32))
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash, provider, provider_sub) VALUES (?, ?, ?, ?, ?)",
            (clean_name, clean_email, dummy_hash, provider, provider_sub),
        )
        conn.commit()
        return cursor.lastrowid


def _http_post_form(url: str, form_data: dict) -> dict:
    encoded = urllib.parse.urlencode(form_data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=encoded,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))


def _http_get_json(url: str, headers: Optional[dict] = None) -> dict:
    req = urllib.request.Request(url, headers=headers or {"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))


def _redirect_auth_error(msg: str, request: Optional[Request] = None) -> RedirectResponse:
    target = f"{get_frontend_url(request)}/index.html#auth_error={urllib.parse.quote(msg)}"
    return RedirectResponse(url=target, status_code=302)


def _redirect_auth_success(token: str, request: Optional[Request] = None) -> RedirectResponse:
    target = f"{get_frontend_url(request)}/index.html#auth_token={urllib.parse.quote(token)}"
    return RedirectResponse(url=target, status_code=302)


FIREBASE_CONFIG_PATH = os.path.abspath(os.path.join(BASE_DIR, "..", "firebase-applet-config.json"))
_FIREBASE_PUBLIC_KEYS = ("apiKey", "authDomain", "projectId", "appId", "messagingSenderId", "storageBucket")


def load_firebase_web_config() -> Optional[dict]:
    if not os.path.exists(FIREBASE_CONFIG_PATH):
        return None
    try:
        with open(FIREBASE_CONFIG_PATH, encoding="utf-8") as f:
            raw = json.load(f)
        cfg = {k: raw[k] for k in _FIREBASE_PUBLIC_KEYS if raw.get(k)}
        if cfg.get("apiKey") and cfg.get("authDomain") and cfg.get("projectId"):
            return cfg
    except Exception:
        pass
    return None


class FirebaseAuthRequest(BaseModel):
    id_token: str = Field(..., min_length=20)


# === Kimlik Doğrulama Endpoint'leri ===
@app.get("/auth/providers")
def get_auth_providers():
    """Hangi sosyal medya OAuth sağlayıcılarının aktif olduğunu bildirir."""
    fb_cfg = load_firebase_web_config()
    return {
        "email": True,
        "google": bool(fb_cfg) or bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET")),
        "apple": bool(os.getenv("APPLE_CLIENT_ID") and os.getenv("APPLE_CLIENT_SECRET")),
        "firebase_google": bool(fb_cfg),
        "firebase_config": fb_cfg,
    }


@app.post("/auth/firebase")
def auth_firebase(data: FirebaseAuthRequest):
    """Firebase Auth Google kimlik belirtecini (ID Token) doğrular ve oturum açar."""
    fb_cfg = load_firebase_web_config()
    if not fb_cfg or not fb_cfg.get("apiKey"):
        raise HTTPException(status_code=503, detail="Firebase Google girişi henüz yapılandırılmadı.")

    lookup_url = f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={urllib.parse.quote(fb_cfg['apiKey'])}"
    req = urllib.request.Request(
        lookup_url,
        data=json.dumps({"idToken": data.id_token}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            res = json.loads(r.read().decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=401, detail="Google oturumu doğrulanamadı. Lütfen tekrar deneyin.")

    users_list = res.get("users") or []
    if not users_list:
        raise HTTPException(status_code=401, detail="Geçersiz Google kimlik bilgisi.")

    uinfo = users_list[0]
    local_id = str(uinfo.get("localId") or "").strip()
    email = str(uinfo.get("email") or "").strip().lower()
    display_name = str(uinfo.get("displayName") or "").strip()
    if not local_id or not email:
        raise HTTPException(status_code=401, detail="Google hesabından e-posta bilgisi alınamadı.")

    user_id = _upsert_oauth_user("google", local_id, email, display_name)
    token = create_session(user_id)
    with get_db_connection() as conn:
        row = conn.execute("SELECT id, name, email FROM users WHERE id = ?", (user_id,)).fetchone()
    attempts = get_user_attempts(user_id)
    return {
        "token": token,
        "user": {
            "id": row["id"] if row else user_id,
            "name": row["name"] if row else (display_name or email.split("@")[0]),
            "email": row["email"] if row else email,
        },
        "attempts": attempts,
        "completed_levels": [a["level"] for a in attempts],
    }


@app.get("/auth/oauth/{provider}")
def start_oauth(provider: str, request: Request):
    p = provider.strip().lower()
    callback = f"{get_backend_url(request)}/auth/callback/{p}"

    if p == "google":
        cid = os.getenv("GOOGLE_CLIENT_ID")
        csec = os.getenv("GOOGLE_CLIENT_SECRET")
        if not (cid and csec):
            raise HTTPException(status_code=503, detail="Google OAuth ayarları (.env) henüz tamamlanmadı.")
        state = _create_oauth_state("google")
        params = urllib.parse.urlencode(
            {
                "client_id": cid,
                "redirect_uri": callback,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "prompt": "select_account",
            }
        )
        return RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}", status_code=302)

    if p == "apple":
        cid = os.getenv("APPLE_CLIENT_ID")
        csec = os.getenv("APPLE_CLIENT_SECRET")
        if not (cid and csec):
            raise HTTPException(status_code=503, detail="Apple OAuth ayarları henüz tamamlanmadı.")
        state = _create_oauth_state("apple")
        params = urllib.parse.urlencode(
            {
                "client_id": cid,
                "redirect_uri": callback,
                "response_type": "code",
                "response_mode": "form_post",
                "scope": "name email",
                "state": state,
            }
        )
        return RedirectResponse(f"https://appleid.apple.com/auth/authorize?{params}", status_code=302)

    raise HTTPException(status_code=404, detail="Desteklenmeyen giriş sağlayıcısı.")


@app.get("/auth/callback/google")
def callback_google(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
):
    if error or not code:
        return _redirect_auth_error("Google girişi iptal edildi.", request)
    if not _consume_oauth_state(state or "", "google"):
        return _redirect_auth_error("Geçersiz veya süresi dolmuş Google oturum doğrulaması (state).", request)
    try:
        tokens = _http_post_form(
            "https://oauth2.googleapis.com/token",
            {
                "code": code,
                "client_id": os.getenv("GOOGLE_CLIENT_ID", ""),
                "client_secret": os.getenv("GOOGLE_CLIENT_SECRET", ""),
                "redirect_uri": f"{get_backend_url(request)}/auth/callback/google",
                "grant_type": "authorization_code",
            },
        )
        profile = _http_get_json(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        email = profile.get("email")
        if not email or not profile.get("email_verified", True):
            return _redirect_auth_error("Google hesabından doğrulanmış e-posta alınamadı.", request)
        user_id = _upsert_oauth_user("google", str(profile.get("sub", "")), email, profile.get("name", ""))
        return _redirect_auth_success(create_session(user_id), request)
    except Exception:
        return _redirect_auth_error("Google girişi tamamlanırken bir hata oluştu.", request)


@app.post("/auth/callback/apple")
async def callback_apple(request: Request):
    raw_body = (await request.body()).decode("utf-8", errors="ignore")
    form = {k: v[0] for k, v in urllib.parse.parse_qs(raw_body).items() if v}
    code = form.get("code")
    state = form.get("state")
    user = form.get("user")
    error = form.get("error")
    if error or not code:
        return _redirect_auth_error("Apple girişi iptal edildi.", request)
    if not _consume_oauth_state(state or "", "apple"):
        return _redirect_auth_error("Geçersiz veya süresi dolmuş Apple oturum doğrulaması (state).", request)
    try:
        tokens = _http_post_form(
            "https://appleid.apple.com/auth/token",
            {
                "client_id": os.getenv("APPLE_CLIENT_ID", ""),
                "client_secret": os.getenv("APPLE_CLIENT_SECRET", ""),
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": f"{get_backend_url(request)}/auth/callback/apple",
            },
        )
        id_token = tokens.get("id_token", "")
        parts = id_token.split(".")
        if len(parts) < 2:
            return _redirect_auth_error("Apple kimlik doğrulama yanıtı geçersiz.", request)
        padded = parts[1] + "=" * (-len(parts[1]) % 4)
        claims = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        email = claims.get("email")
        sub = str(claims.get("sub", ""))
        if not email:
            return _redirect_auth_error("Apple hesabından e-posta bilgisi alınamadı.", request)
        display_name = ""
        if user:
            try:
                uobj = json.loads(user)
                nm = uobj.get("name", {})
                display_name = f"{nm.get('firstName', '')} {nm.get('lastName', '')}".strip()
            except Exception:
                pass
        user_id = _upsert_oauth_user("apple", sub, email, display_name)
        return _redirect_auth_success(create_session(user_id), request)
    except Exception:
        return _redirect_auth_error("Apple girişi tamamlanırken bir hata oluştu.", request)


@app.post("/auth/register")
def auth_register(data: AuthRegisterRequest):
    email = data.email.strip().lower()
    name = data.name.strip()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Geçerli bir e-posta adresi giriniz.")

    with get_db_connection() as conn:
        existing = conn.execute("SELECT id FROM users WHERE LOWER(email) = ?", (email,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="Bu e-posta adresi zaten kayıtlı. Lütfen giriş yapın.")
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, hash_password(data.password)),
        )
        conn.commit()
        user_id = cursor.lastrowid

    token = create_session(user_id)
    return {
        "token": token,
        "user": {"id": user_id, "name": name, "email": email},
        "attempts": [],
        "completed_levels": [],
    }


@app.post("/auth/login")
def auth_login(data: AuthLoginRequest):
    email = data.email.strip().lower()
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash FROM users WHERE LOWER(email) = ?",
            (email,),
        ).fetchone()
    if not row or not verify_password(data.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="E-posta veya şifre hatalı.")

    token = create_session(row["id"])
    attempts = get_user_attempts(row["id"])
    return {
        "token": token,
        "user": {"id": row["id"], "name": row["name"], "email": row["email"]},
        "attempts": attempts,
        "completed_levels": [a["level"] for a in attempts],
    }


@app.post("/auth/logout")
def auth_logout(authorization: Optional[str] = Header(default=None)):
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        if token:
            with get_db_connection() as conn:
                conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))
                conn.commit()
    return {"status": "ok"}


@app.get("/auth/me")
def auth_me(user: dict = Depends(require_user)):
    attempts = get_user_attempts(user["id"])
    return {
        "user": user,
        "attempts": attempts,
        "completed_levels": [a["level"] for a in attempts],
    }


@app.get("/exam-attempts/my")
def my_exam_attempts(user: dict = Depends(require_user)):
    attempts = get_user_attempts(user["id"])
    return {
        "attempts": attempts,
        "completed_levels": [a["level"] for a in attempts],
    }


def _get_active_organization(code: Optional[str]) -> Optional[Dict[str, Any]]:
    clean = (code or "").strip().upper()
    if not clean:
        return None
    now_iso = datetime.now(timezone.utc).isoformat()
    try:
        with get_db_connection() as conn:
            row = conn.execute(
                "SELECT * FROM organizations WHERE code = ? AND is_active = 1",
                (clean,),
            ).fetchone()
        if not row:
            return None
        org = dict(row)
        if org.get("expires_at") and org["expires_at"] < now_iso:
            return None
        return org
    except Exception:
        return None


def _count_user_attempts(user_id: int) -> int:
    with get_db_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM exam_attempts WHERE user_id = ?", (user_id,)).fetchone()
        return int(row["cnt"] if row else 0)


def _enforce_exam_paywall_if_needed(user: Optional[dict], org_code: Optional[str] = None) -> bool:
    """Üye Pro ise veya geçerli kurumsal koda sahipse True döner; değilse 1 ücretsiz sınav sonrası 402 döner."""
    if _get_active_organization(org_code):
        return True
    if not user:
        return False
    is_pro = len(_get_user_active_entitlements(user["id"])) > 0
    if is_pro:
        return True
    if _is_paywall_enforced() and _count_user_attempts(user["id"]) >= 1:
        raise HTTPException(
            status_code=402,
            detail="Ücretsiz 1 sınav hakkını tamamladın! 2. sınav ve tüm sınıflar için ilk yıla özel Neş'eli Pro paketine geçebilirsin.",
        )
    return False


@app.post("/exam-attempts/")
def save_exam_attempt(
    data: ExamAttemptRequest,
    user: dict = Depends(require_user),
    x_org_code: Optional[str] = Header(default=None),
):
    level = data.level.strip()
    active_org = _get_active_organization(x_org_code)
    org_code = active_org["code"] if active_org else ""
    is_pro = len(_get_user_active_entitlements(user["id"])) > 0 or bool(active_org)
    existing = has_attempted_level(user["id"], level)
    if existing and not is_pro:
        raise HTTPException(
            status_code=409,
            detail="Bu sınava daha önce girdiniz. Sınırsız tekrar için Neş'eli Pro paketine geçebilirsiniz.",
        )

    completed_at = datetime.now(timezone.utc).isoformat()
    level_rules = get_level_rules(level)
    canonical_net = compute_net_score(data.correct_count, data.wrong_count, level_rules["penalty_divisor"])
    try:
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO exam_attempts
                    (user_id, level, correct_count, wrong_count, blank_count,
                     net_score, score_pct, group_name, duration_sec, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, level) DO UPDATE SET
                    correct_count = excluded.correct_count,
                    wrong_count = excluded.wrong_count,
                    blank_count = excluded.blank_count,
                    net_score = excluded.net_score,
                    score_pct = excluded.score_pct,
                    group_name = excluded.group_name,
                    duration_sec = excluded.duration_sec,
                    completed_at = excluded.completed_at
                """,
                (
                    user["id"],
                    level,
                    data.correct_count,
                    data.wrong_count,
                    data.blank_count,
                    canonical_net,
                    data.score_pct,
                    data.group_name.strip(),
                    data.duration_sec,
                    completed_at,
                ),
            )
            conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Bu sınava daha önce girdiniz. Her sınava yalnızca bir kez girilebilir.",
        )

    cohort_info = None
    try:
        cohort_info = _assign_student_to_level_cohort(
            level=level,
            group_key=None,
            group_name=data.group_name.strip(),
            member_key=f"user:{user['id']}",
            student_name=user.get("name") or "",
            email=user.get("email") or "",
            score_pct=data.score_pct,
            net_score=canonical_net,
            org_code=org_code,
        )
    except Exception:
        cohort_info = None

    attempts = get_user_attempts(user["id"])
    return {
        "status": "ok",
        "attempts": attempts,
        "completed_levels": [a["level"] for a in attempts],
        "cohort": cohort_info,
    }


# === Çeviri ve Soru Yardımcıları ===
def normalize_text(value: str) -> str:
    return (
        value.strip()
        .lower()
        .replace("\u2212", "-")
        .replace("\u2019", "'")
        .replace("\u00d7", "x")
        .replace(",", ".")
    )


SKIP_SHORT_UNITS = {
    "cm", "km", "mm", "dm", "kg", "gr", "mg", "ml", "lt", "sn",
    "dk", "sa", "ha", "tl", "pi", "xy", "ab", "ac", "bc", "cd",
}
_MEM_TRANSLATION_CACHE: Dict[tuple, str] = {}


def needs_translation(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    low = stripped.lower()
    if len(low) <= 3 and low in SKIP_SHORT_UNITS:
        return False
    return bool(WORD_RE.search(stripped))


def _clean_translated_text(val: object) -> str:
    if isinstance(val, list) and val:
        val = val[0]
    if not isinstance(val, str):
        return ""
    cleaned = val.replace("\u200b", "").strip()
    if "MYMEMORY WARNING" in cleaned.upper():
        return ""
    return cleaned


def _translate_chunk_clients5(texts: List[str], target_lang: str) -> Dict[str, str]:
    """Tek bir HTTP POST isteğiyle toplu çeviri yapar (Cloud Run IP'lerinde 429'a takılmaz)."""
    gl = GOOGLE_LANG_MAP.get(target_lang)
    if not gl or not texts:
        return {}
    url = f"https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=tr&tl={gl}"
    form = urllib.parse.urlencode([("q", t) for t in texts]).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=form,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            res = json.loads(r.read().decode("utf-8"))
        if isinstance(res, list) and len(res) == len(texts):
            out: Dict[str, str] = {}
            for src, item in zip(texts, res):
                tr_text = _clean_translated_text(item)
                if tr_text:
                    out[src] = tr_text
            return out
    except Exception:
        pass
    return {}


def _fetch_translation_remote(text: str, target_lang: str) -> Optional[str]:
    gl = GOOGLE_LANG_MAP.get(target_lang)
    if gl:
        # 1) clients5 tekil istek
        single_map = _translate_chunk_clients5([text], target_lang)
        if text in single_map:
            return single_map[text]

        # 2) translate.googleapis.com yedek
        try:
            url = (
                "https://translate.googleapis.com/translate_a/single"
                f"?client=gtx&sl=tr&tl={gl}&dt=t&q={urllib.parse.quote(text)}"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                res = json.loads(r.read().decode("utf-8"))
                translated = _clean_translated_text(
                    "".join(part[0] for part in res[0] if part and part[0])
                )
                if translated:
                    return translated
        except Exception:
            pass

    ml = MYMEMORY_LANG_MAP.get(target_lang)
    if ml:
        try:
            url = (
                "https://api.mymemory.translated.net/get"
                f"?q={urllib.parse.quote(text)}&langpair=tr|{ml}"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                res = json.loads(r.read().decode("utf-8"))
                translated = _clean_translated_text(
                    (res.get("responseData", {}) or {}).get("translatedText", "")
                )
                if translated:
                    return translated
        except Exception:
            pass

    return None


_NES_UPPER_RE = re.compile(r"(?<!\w)NEŞ(?!\w)")
_NES_BRAND_RE = re.compile(r"(?<!\w)Neş(?:['’]eli|eli)?(?!\w)")
_RESTORE_UPPER_RE = re.compile(r"x\s*nes\s*upper\s*x", re.I)
_RESTORE_BRAND_RE = re.compile(r"x\s*nes\s*brand\s*x", re.I)


def _protect_nes_brand(text: str) -> str:
    if not text or ("Neş" not in text and "NEŞ" not in text):
        return text
    out = _NES_UPPER_RE.sub("XNESUPPERX", text)
    out = _NES_BRAND_RE.sub("XNESBRANDX", out)
    return out


def _restore_nes_brand(text: str) -> str:
    if not text:
        return text
    out = _RESTORE_UPPER_RE.sub("NEŞ", text)
    out = _RESTORE_BRAND_RE.sub("Neş", out)
    return out


def _has_nes_brand(text: str) -> bool:
    return bool(text and (_NES_UPPER_RE.search(text) or _NES_BRAND_RE.search(text)))


def translate_batch(texts: List[str], target_lang: str) -> Dict[str, str]:
    lang = (target_lang or "tr").strip().lower()
    unique_texts = list(dict.fromkeys(t for t in texts if t is not None))
    result = {t: t for t in unique_texts}

    if lang == "tr" or lang not in GOOGLE_LANG_MAP:
        return result

    candidates = [t for t in unique_texts if needs_translation(t)]
    if not candidates:
        return result

    # 1) Bellek içi önbellek
    need_db: List[str] = []
    for text in candidates:
        mem_val = _MEM_TRANSLATION_CACHE.get((text, lang))
        if mem_val and (not _has_nes_brand(text) or "Neş" in mem_val or "NEŞ" in mem_val):
            result[text] = mem_val
        else:
            need_db.append(text)

    if not need_db:
        return result

    # 2) SQLite önbelleği
    missing: List[str] = []
    try:
        with get_db_connection() as conn:
            placeholders = ",".join("?" for _ in need_db)
            rows = conn.execute(
                f"""
                SELECT source_text, translated_text
                FROM translation_cache
                WHERE target_lang = ? AND source_text IN ({placeholders})
                """,
                [lang, *need_db],
            ).fetchall()
            cached_map = {row["source_text"]: row["translated_text"] for row in rows}
    except Exception:
        cached_map = {}

    for text in need_db:
        cached_val = cached_map.get(text)
        if cached_val and (not _has_nes_brand(text) or "Neş" in cached_val or "NEŞ" in cached_val):
            result[text] = cached_val
            _MEM_TRANSLATION_CACHE[(text, lang)] = cached_val
        else:
            missing.append(text)

    if not missing:
        return result

    # 3) Toplu POST çeviri (Neş markasını koruyarak, 20'şerli paketler halinde)
    protected_pairs = [(orig, _protect_nes_brand(orig)) for orig in missing]
    new_entries = []
    still_missing: List[tuple[str, str]] = []
    chunk_size = 20
    chunks = [protected_pairs[i : i + chunk_size] for i in range(0, len(protected_pairs), chunk_size)]

    if len(chunks) == 1:
        chunk_res = _translate_chunk_clients5([p for _, p in chunks[0]], lang)
        for orig, prot in chunks[0]:
            tr_val = chunk_res.get(prot)
            if tr_val:
                tr_val = _restore_nes_brand(tr_val)
                result[orig] = tr_val
                _MEM_TRANSLATION_CACHE[(orig, lang)] = tr_val
                new_entries.append((orig, lang, tr_val))
            else:
                still_missing.append((orig, prot))
    else:
        with ThreadPoolExecutor(max_workers=min(4, len(chunks))) as pool:
            futs = [(ch, pool.submit(_translate_chunk_clients5, [p for _, p in ch], lang)) for ch in chunks]
            for ch, fut in futs:
                chunk_res = fut.result()
                for orig, prot in ch:
                    tr_val = chunk_res.get(prot)
                    if tr_val:
                        tr_val = _restore_nes_brand(tr_val)
                        result[orig] = tr_val
                        _MEM_TRANSLATION_CACHE[(orig, lang)] = tr_val
                        new_entries.append((orig, lang, tr_val))
                    else:
                        still_missing.append((orig, prot))

    # 4) Toplu istekte çevrilemeyen kaldıysa tekil yedek sağlayıcıları dene
    if still_missing:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {orig: pool.submit(_fetch_translation_remote, prot, lang) for orig, prot in still_missing}
            for orig, fut in futures.items():
                translated = fut.result()
                if translated:
                    translated = _restore_nes_brand(translated)
                    result[orig] = translated
                    _MEM_TRANSLATION_CACHE[(orig, lang)] = translated
                    new_entries.append((orig, lang, translated))

    if new_entries:
        try:
            with get_db_connection() as conn:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO translation_cache (source_text, target_lang, translated_text)
                    VALUES (?, ?, ?)
                    """,
                    new_entries,
                )
                conn.commit()
        except Exception:
            pass

    return result


def translate_question_list(
    raw_questions: List[dict],
    lang: str,
    rules: Optional[Dict[str, int]] = None,
    level: str = "",
) -> List[dict]:
    safe_lang = (lang or "tr").strip().lower()
    if safe_lang not in SUPPORTED_LANGS:
        safe_lang = "tr"

    normalized_items = []
    for q in raw_questions:
        q_tr = str(q.get("question_tr", q.get("question", "")))
        a_tr = str(q.get("answer_tr", q.get("answer", "")))
        opts_raw = q.get("options_tr") if q.get("options_tr") is not None else q.get("options")
        opts_tr = [str(x) for x in opts_raw] if isinstance(opts_raw, list) else []
        a_key = q.get("answer_key")
        if not a_key and opts_tr and a_tr in opts_tr:
            a_key = LETTERS[opts_tr.index(a_tr)]
        opt_cnt = q.get("option_count") or (rules["option_count"] if rules else len(opts_tr) or 5)
        pen_div = q.get("penalty_divisor")
        if pen_div is None:
            pen_div = rules["penalty_divisor"] if rules else 4
        diff_tag = q.get("difficulty") or ""
        normalized_items.append(
            {
                "question_tr": q_tr,
                "answer_tr": a_tr,
                "options_tr": opts_tr,
                "answer_key": a_key,
                "option_count": opt_cnt,
                "penalty_divisor": pen_div,
                "difficulty": diff_tag,
            }
        )

    if safe_lang == "tr":
        return [
            {
                "question": item["question_tr"],
                "answer": item["answer_tr"],
                "options": item["options_tr"],
                "answer_key": item["answer_key"],
                "question_tr": item["question_tr"],
                "answer_tr": item["answer_tr"],
                "options_tr": item["options_tr"],
                "option_count": item["option_count"],
                "penalty_divisor": item["penalty_divisor"],
                "difficulty": item["difficulty"],
            }
            for item in normalized_items
        ]

    all_texts: List[str] = []
    for item in normalized_items:
        all_texts.append(item["question_tr"])
        all_texts.append(item["answer_tr"])
        all_texts.extend(item["options_tr"])

    tmap = translate_batch(all_texts, safe_lang)
    return [
        {
            "question": tmap.get(item["question_tr"], item["question_tr"]),
            "answer": tmap.get(item["answer_tr"], item["answer_tr"]),
            "options": [tmap.get(o, o) for o in item["options_tr"]],
            "answer_key": item["answer_key"],
            "question_tr": item["question_tr"],
            "answer_tr": item["answer_tr"],
            "options_tr": item["options_tr"],
            "option_count": item["option_count"],
            "penalty_divisor": item["penalty_divisor"],
            "difficulty": item["difficulty"],
        }
        for item in normalized_items
    ]


def load_questions():
    try:
        with open(QUESTIONS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Soru dosyası okunamadı: {e}")


@app.get("/get-questions/{level}")
def get_questions(
    level: str,
    lang: str = Query(default="tr"),
    user: Optional[dict] = Depends(get_optional_user),
    x_org_code: Optional[str] = Header(default=None),
):
    data = load_questions()

    if level not in data:
        raise HTTPException(status_code=404, detail="Bu seviye için soru bulunamadı.")

    # 2. sınavdan itibaren (ücretsiz 1 sınav hakkı sonrası) Pro veya Kurumsal Lisans kontrolü
    is_pro = _enforce_exam_paywall_if_needed(user, x_org_code)

    # Giriş yapmış ve Pro olmayan öğrenci bu sınava daha önce girdiyse backend seviyesinde engelle
    if user and not is_pro:
        prev = has_attempted_level(user["id"], level)
        if prev:
            raise HTTPException(
                status_code=403,
                detail=f"Bu sınava daha önce girdiniz (Net: {prev['net_score']}, %{prev['score_pct']}). Sınırsız tekrar için Neş'eli Pro'ya geçebilirsiniz.",
            )

    easy = data[level].get("kolay", [])
    medium = data[level].get("orta", [])
    hard = data[level].get("zor", [])

    lower_level = level.lower()
    if lower_level.startswith(("ilkokul_", "ortaokul_", "lise_")):
        total_count = 20
    else:
        total_count = 40

    easy_count = total_count // 2
    medium_count = total_count // 3
    hard_count = total_count - easy_count - medium_count

    selected_questions = []
    for q in random.sample(easy, min(len(easy), easy_count)):
        selected_questions.append({**q, "difficulty": "kolay"})
    for q in random.sample(medium, min(len(medium), medium_count)):
        selected_questions.append({**q, "difficulty": "orta"})
    for q in random.sample(hard, min(len(hard), hard_count)):
        selected_questions.append({**q, "difficulty": "zor"})

    random.shuffle(selected_questions)
    rules = get_level_rules(level)
    return translate_question_list(selected_questions, lang, rules=rules, level=level)


@app.post("/translate-questions/")
def translate_questions(payload: TranslateQuestionsRequest):
    raw_items = [q.model_dump() for q in payload.questions]
    return translate_question_list(raw_items, payload.target_lang)


@app.post("/translate-texts/")
def translate_texts(payload: TranslateTextsRequest):
    safe_lang = (payload.target_lang or "tr").strip().lower()
    if safe_lang not in SUPPORTED_LANGS:
        safe_lang = "tr"
    cleaned = [str(t)[:1200] for t in (payload.texts or [])[:180] if isinstance(t, str) and t.strip()]
    if safe_lang == "tr" or not cleaned:
        return {"lang": safe_lang, "translations": {t: t for t in cleaned}}
    tmap = translate_batch(cleaned, safe_lang)
    return {"lang": safe_lang, "translations": tmap}


@app.post("/check-answer/")
def check_answer(data: AnswerRequest):
    all_data = load_questions()
    req_q = data.question.strip().lower()
    req_a = normalize_text(data.answer)

    for qset in all_data.values():
        for difficulty in ("kolay", "orta", "zor"):
            for q in qset.get(difficulty, []):
                if q["question"].strip().lower() == req_q:
                    correct_raw = str(q["answer"])
                    key = q.get("answer_key", "")
                    if req_a == normalize_text(correct_raw) or (key and req_a == key.lower()):
                        return {"correct": True, "answer_key": key, "result": "✅ Doğru cevap!"}
                    return {
                        "correct": False,
                        "correct_answer": correct_raw,
                        "answer_key": key,
                        "result": f"❌ Yanlış. Doğru cevap: {key + ') ' if key else ''}{correct_raw}",
                    }
    return {"correct": False, "result": "⚠️ Soru bulunamadı."}


_QUESTION_HASH_INDEX_CACHE: Optional[Dict[str, Dict[str, str]]] = None


def _get_report_token_secret() -> bytes:
    secret = (
        os.getenv("REPORT_TOKEN_SECRET", "").strip()
        or os.getenv("SESSION_SECRET", "").strip()
        or "neseli-matematik-pdf-report-token-v1"
    )
    return secret.encode("utf-8")


def _question_hash_8(text: str) -> str:
    return hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()[:8]


def _get_question_hash_index() -> Dict[str, Dict[str, str]]:
    global _QUESTION_HASH_INDEX_CACHE
    if _QUESTION_HASH_INDEX_CACHE is not None:
        return _QUESTION_HASH_INDEX_CACHE
    idx: Dict[str, Dict[str, str]] = {}
    try:
        all_data = load_questions()
        for qset in all_data.values():
            if not isinstance(qset, dict):
                continue
            for diff in ("kolay", "orta", "zor"):
                for q in qset.get(diff, []) or []:
                    q_text = str(q.get("question") or "").strip()
                    if not q_text:
                        continue
                    h = _question_hash_8(q_text)
                    idx[h] = {
                        "question": q_text,
                        "answer": str(q.get("answer") or ""),
                        "difficulty": diff,
                    }
    except Exception:
        pass
    _QUESTION_HASH_INDEX_CACHE = idx
    return idx


def _sign_report_body(body_b64: str) -> str:
    digest = hmac.new(_get_report_token_secret(), body_b64.encode("ascii"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest[:8]).decode("ascii").rstrip("=")


def _encode_stateless_report_token(report_dict: Dict[str, Any]) -> Optional[str]:
    """KVKK uyumlu (e-posta/telefon içermeyen) soğuk-başlatma dayanıklı PDF raporu tokeni üretir."""
    q_index = _get_question_hash_index()
    status_to_code = {"correct": "c", "wrong": "w", "blank": "b"}
    diff_to_code = {"kolay": "k", "orta": "o", "zor": "z"}

    compact_answers = []
    for ans in (report_dict.get("answers") or [])[:60]:
        q_tr = str(ans.get("question_tr") or ans.get("question") or "").strip()
        h = _question_hash_8(q_tr) if q_tr else ""
        st_code = status_to_code.get(str(ans.get("status") or "blank").lower(), "b")
        c_let = str(ans.get("chosen_letter") or "-")[:4]
        r_let = str(ans.get("correct_letter") or "")[:4]
        c_txt = str(ans.get("chosen_text") or "")[:48] if st_code == "w" else ""
        if h and h in q_index:
            compact_answers.append([h, c_let, r_let, st_code, c_txt])
        else:
            d_code = diff_to_code.get(str(ans.get("difficulty") or "orta").lower(), "o")
            compact_answers.append([
                "",
                c_let,
                r_let,
                st_code,
                c_txt,
                str(ans.get("question") or "")[:120],
                str(ans.get("correct_answer") or "")[:48],
                d_code,
            ])

    compact_payload = {
        "n": str(report_dict.get("student_name") or "Öğrenci")[:70],
        "l": str(report_dict.get("level") or "")[:40],
        "ll": str(report_dict.get("level_label") or "")[:60],
        "g": str(report_dict.get("group_name") or "")[:60],
        "sp": str(report_dict.get("support") or "")[:24],
        "c": int(report_dict.get("correct_count", 0) or 0),
        "w": int(report_dict.get("wrong_count", 0) or 0),
        "b": int(report_dict.get("blank_count", 0) or 0),
        "t": int(report_dict.get("total_questions", 0) or 0),
        "nt": round(float(report_dict.get("net_score", 0.0) or 0.0), 2),
        "sc": int(report_dict.get("score_pct", 0) or 0),
        "pd": int(report_dict.get("penalty_divisor", 0) or 0),
        "d": int(report_dict.get("duration_sec", 0) or 0),
        "dt": str(report_dict.get("created_at_label") or "")[:24],
        "on": str(report_dict.get("org_name") or "")[:60],
        "a": compact_answers,
    }
    try:
        raw = json.dumps(compact_payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        compressed = zlib.compress(raw, level=9)
        body_b64 = base64.urlsafe_b64encode(compressed).decode("ascii").rstrip("=")
        sig = _sign_report_body(body_b64)
        token = f"s1.{body_b64}.{sig}"
        return token if len(token) <= 1400 else None
    except Exception:
        return None


def _decode_stateless_report_token(token: str) -> Optional[Dict[str, Any]]:
    if not token or not token.startswith("s1."):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    _, body_b64, sig = parts
    expected_sig = _sign_report_body(body_b64)
    if not hmac.compare_digest(sig, expected_sig):
        return None

    try:
        padded = body_b64 + "=" * (-len(body_b64) % 4)
        compressed = base64.urlsafe_b64decode(padded.encode("ascii"))
        raw = zlib.decompress(compressed)
        if len(raw) > 200_000:
            return None
        p = json.loads(raw.decode("utf-8"))
    except Exception:
        return None

    q_index = _get_question_hash_index()
    code_to_status = {"c": "correct", "w": "wrong", "b": "blank"}
    code_to_diff = {"k": "kolay", "o": "orta", "z": "zor"}

    answers = []
    for item in p.get("a") or []:
        if not isinstance(item, list) or len(item) < 4:
            continue
        h = str(item[0] or "")
        c_let = str(item[1] or "-")
        r_let = str(item[2] or "")
        status = code_to_status.get(str(item[3] or "b"), "blank")
        c_txt = str(item[4] or "") if len(item) > 4 else ""
        matched = q_index.get(h) if h else None
        if matched:
            q_text = matched["question"]
            r_ans = matched["answer"]
            diff = matched["difficulty"]
            if status == "correct" and not c_txt:
                c_txt = r_ans
        else:
            q_text = str(item[5] or "-") if len(item) > 5 else "-"
            r_ans = str(item[6] or "") if len(item) > 6 else ""
            diff = code_to_diff.get(str(item[7] or "o"), "orta") if len(item) > 7 else "orta"
            if status == "correct" and not c_txt:
                c_txt = r_ans
        answers.append({
            "question": q_text,
            "difficulty": diff,
            "chosen_letter": c_let,
            "chosen_text": c_txt,
            "correct_letter": r_let,
            "correct_answer": r_ans,
            "status": status,
        })

    return {
        "student_name": p.get("n") or "Öğrenci",
        "level": p.get("l") or "",
        "level_label": p.get("ll") or p.get("l") or "-",
        "group_name": p.get("g") or "-",
        "support": p.get("sp") or "-",
        "correct_count": int(p.get("c", 0) or 0),
        "wrong_count": int(p.get("w", 0) or 0),
        "blank_count": int(p.get("b", 0) or 0),
        "total_questions": int(p.get("t", 0) or 0),
        "net_score": float(p.get("nt", 0.0) or 0.0),
        "score_pct": int(p.get("sc", 0) or 0),
        "penalty_divisor": int(p.get("pd", 0) or 0),
        "duration_sec": int(p.get("d", 0) or 0),
        "created_at_label": p.get("dt") or "",
        "org_name": p.get("on") or "",
        "answers": answers,
    }


def _build_report_dict_from_registration(data: RegisterRequest) -> Dict[str, Any]:
    er = data.exam_report
    rules = get_level_rules(data.level)
    org = _get_active_organization(data.org_code)
    org_brand = (org.get("pdf_brand_title") or org.get("name") or "") if org else ""
    answers_list: List[Dict[str, Any]] = []
    if er and er.answers:
        for item in er.answers[:120]:
            answers_list.append({
                "question": item.question,
                "question_tr": item.question_tr or item.question,
                "difficulty": (item.difficulty or "orta").lower(),
                "chosen_letter": item.chosen_letter or "-",
                "chosen_text": item.chosen_text or "",
                "correct_letter": item.correct_letter or "",
                "correct_answer": item.correct_answer or "",
                "correct_answer_tr": item.correct_answer_tr or item.correct_answer or "",
                "status": (item.status or "blank").lower(),
                "scratch_note": item.scratch_note or "",
            })

    correct_c = er.correct_count if er else 0
    wrong_c = er.wrong_count if er else 0
    blank_c = er.blank_count if er else 0
    total_q = er.total_questions if er and er.total_questions > 0 else max(len(answers_list), correct_c + wrong_c + blank_c)
    penalty_div = rules["penalty_divisor"]
    if er and (correct_c + wrong_c + blank_c) > 0:
        net_val = compute_net_score(correct_c, wrong_c, penalty_div)
    elif er and er.net_score is not None:
        net_val = round(float(er.net_score), 2)
    else:
        net_val = compute_net_score(correct_c, wrong_c, penalty_div)

    score_pct = data.score
    if score_pct is None:
        score_pct = max(0, min(100, round((net_val / max(1, total_q)) * 100))) if total_q > 0 else 0

    now_tr = datetime.now(timezone(timedelta(hours=3)))
    return {
        "student_name": data.name.strip(),
        "org_name": org_brand,
        "org_code": org["code"] if org else "",
        "email": data.email.strip(),
        "phone": data.phone.strip(),
        "support": data.support.strip(),
        "level": data.level.strip(),
        "level_label": (er.level_label.strip() if (er and er.level_label) else data.level.strip().upper()),
        "group_name": (data.group_name.strip() if data.group_name else "-"),
        "correct_count": correct_c,
        "wrong_count": wrong_c,
        "blank_count": blank_c,
        "total_questions": total_q,
        "net_score": round(net_val, 2),
        "score_pct": score_pct,
        "penalty_divisor": penalty_div,
        "duration_sec": er.duration_sec if er else 0,
        "lang": (er.lang if (er and er.lang) else "tr"),
        "difficulty_stats": er.difficulty_stats if er else None,
        "advice": er.advice if er else None,
        "answers": answers_list,
        "created_at_label": now_tr.strftime("%d.%m.%Y %H:%M"),
    }


def _serve_pdf_report(token: str, download: bool = False) -> Response:
    clean_token = (token or "").strip()
    if clean_token.endswith(".pdf"):
        clean_token = clean_token[:-4]

    pdf_bytes: Optional[bytes] = None
    filename = "neseli-matematik-sonuc-raporu.pdf"

    try:
        with get_db_connection() as conn:
            row = conn.execute(
                "SELECT filename, pdf_bytes FROM exam_reports WHERE token = ?",
                (clean_token,),
            ).fetchone()
            if row:
                filename = row["filename"] or filename
                pdf_bytes = bytes(row["pdf_bytes"])
    except Exception:
        pdf_bytes = None

    if pdf_bytes is None and clean_token.startswith("s1."):
        decoded = _decode_stateless_report_token(clean_token)
        if decoded:
            filename = build_safe_pdf_filename(decoded.get("student_name", ""), decoded.get("level", ""))
            pdf_bytes = generate_exam_result_pdf(decoded, include_contact=False, translate_fn=translate_batch)

    if not pdf_bytes:
        raise HTTPException(status_code=404, detail="Sınav sonucu PDF raporu bulunamadı.")

    disp_type = "attachment" if download else "inline"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disp_type}; filename="{filename}"',
            "Cache-Control": "private, max-age=3600",
            "X-Robots-Tag": "noindex, nofollow",
        },
    )


@app.get("/reports/{token}.pdf")
def get_exam_report_pdf_ext(token: str, download: bool = Query(default=False)):
    return _serve_pdf_report(token, download=download)


@app.get("/reports/{token}")
def get_exam_report_pdf_raw(token: str, download: bool = Query(default=False)):
    return _serve_pdf_report(token, download=download)


def _build_advisor_exam_context(report_dict: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "student_name": report_dict.get("student_name", "Öğrenci"),
        "level": report_dict.get("level", ""),
        "level_label": report_dict.get("level_label", ""),
        "group_name": report_dict.get("group_name", ""),
        "correct_count": report_dict.get("correct_count", 0),
        "wrong_count": report_dict.get("wrong_count", 0),
        "blank_count": report_dict.get("blank_count", 0),
        "total_questions": report_dict.get("total_questions", 0),
        "net_score": report_dict.get("net_score", 0),
        "score_pct": report_dict.get("score_pct", 0),
        "duration_sec": report_dict.get("duration_sec", 0),
        "support": report_dict.get("support", ""),
        "difficulty_stats": report_dict.get("difficulty_stats"),
        "org_code": report_dict.get("org_code") or "",
        "org_name": report_dict.get("org_name") or "",
    }


def _normalize_wa_phone(raw_phone: Optional[str]) -> str:
    digits = re.sub(r"\D+", "", str(raw_phone or ""))
    if not digits:
        return ""
    if len(digits) == 10 and digits.startswith("5"):
        return "90" + digits
    if len(digits) == 11 and digits.startswith("05"):
        return "9" + digits
    if len(digits) >= 10:
        return digits
    return ""


def _build_org_whatsapp_url(org: Optional[dict], text: str) -> str:
    if not org:
        return ""
    wa_digits = _normalize_wa_phone(org.get("contact_phone"))
    if not wa_digits:
        return ""
    return f"https://wa.me/{wa_digits}?text={urllib.parse.quote(text)}"


def _build_qualified_whatsapp_url(
    handoff_summary: str,
    email: str,
    phone: str,
    pdf_url: str,
    org: Optional[dict] = None,
) -> str:
    parts = [
        f"🏢 {org['name']} — ÖĞRENCİ DERS TALEBİ" if org else "🎓 NİTELİKLİ DERS TALEBİ (AI Ön Görüşme Tamamlandı)",
        handoff_summary,
    ]
    contact_bits = []
    if email:
        contact_bits.append(f"E-posta: {email}")
    if phone:
        contact_bits.append(f"WhatsApp: {phone}")
    if contact_bits:
        parts.append(" | ".join(contact_bits))
    if pdf_url:
        parts.append(f"📄 Detaylı PDF Sınav Raporu: {pdf_url}")
    msg = "\n".join(parts)
    if org:
        return _build_org_whatsapp_url(org, msg)
    wa_number = os.getenv("EXPERT_WHATSAPP_NUMBER", "905057074171").strip() or "905057074171"
    return f"https://wa.me/{wa_number}?text={urllib.parse.quote(msg)}"


def _notify_expert_qualified_handoff(
    student_name: str,
    email: str,
    phone: str,
    handoff_summary: str,
    pdf_url: str,
    pdf_token: str,
    pdf_filename: str,
    org: Optional[dict] = None,
) -> bool:
    if not is_smtp_configured():
        return False
    if org:
        expert_to = (org.get("contact_email") or "").strip()
    else:
        expert_to = (
            os.getenv("EXPERT_EMAIL", "").strip()
            or os.getenv("SMTP_FROM", "").strip()
            or os.getenv("SMTP_USER", "").strip()
        )
    if not expert_to:
        return False

    attachments = None
    try:
        pdf_bytes = None
        if pdf_token:
            with get_db_connection() as conn:
                row = conn.execute(
                    "SELECT filename, pdf_bytes FROM exam_reports WHERE token = ?",
                    (pdf_token,),
                ).fetchone()
                if row:
                    pdf_filename = row["filename"] or pdf_filename
                    pdf_bytes = bytes(row["pdf_bytes"])
            if pdf_bytes is None and pdf_token.startswith("s1."):
                decoded = _decode_stateless_report_token(pdf_token)
                if decoded:
                    decoded["email"] = email
                    decoded["phone"] = phone
                    pdf_bytes = generate_exam_result_pdf(decoded, include_contact=True, translate_fn=translate_batch)
        if pdf_bytes:
            attachments = [(pdf_filename, pdf_bytes, "application", "pdf")]
    except Exception:
        attachments = None

    subject_prefix = f"{org['name']} (Kurumsal)" if org else "Neş'eli Matematik"
    subject = f"{subject_prefix} • Nitelikli Ders Talebi ({student_name})"
    body_text = (
        f"{'Kurumunuza kayıtlı' if org else 'Yapay Zeka Eğitim Danışmanı ön görüşmesini tamamlayıp ders aşamasına geçen'} yeni öğrenci talebi:\n\n"
        f"{handoff_summary}\n"
        f"E-posta: {email or '-'}\n"
        f"Telefon (WhatsApp): {phone or '-'}\n\n"
        f"Çevrimiçi PDF Sınav Raporu: {pdf_url or '-'}\n"
    )
    sent, _ = send_email_notification(expert_to, subject, body_text, attachments=attachments)
    return sent


@app.post("/register/")
def register_student(data: RegisterRequest, request: Request):
    created_at = datetime.now(timezone.utc).isoformat()
    active_org = _get_active_organization(data.org_code)
    active_org_code = active_org["code"] if active_org else ""
    try:
        with get_db_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO registrations (name, email, phone, support, level, score, group_name, org_code, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data.name.strip(),
                    data.email.strip(),
                    data.phone.strip(),
                    data.support.strip(),
                    data.level.strip(),
                    data.score,
                    data.group_name.strip() if data.group_name else None,
                    active_org_code,
                    created_at,
                ),
            )
            conn.commit()
            reg_id = cursor.lastrowid
    except Exception:
        raise HTTPException(status_code=500, detail="Kayıt veritabanına yazılamadı.")

    report_dict = _build_report_dict_from_registration(data)
    pdf_filename = build_safe_pdf_filename(report_dict["student_name"], report_dict["level"])
    pdf_url = ""
    pdf_download_url = ""
    pdf_token = ""
    expert_email_sent = False
    student_email_sent = False

    try:
        public_pdf_bytes = generate_exam_result_pdf(report_dict, include_contact=False, translate_fn=translate_batch)
        pdf_token = _encode_stateless_report_token(report_dict) or f"r-{secrets.token_urlsafe(18)}"
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO exam_reports (token, registration_id, filename, pdf_bytes, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (pdf_token, reg_id, pdf_filename, public_pdf_bytes, created_at),
            )
            conn.commit()

        origin = _request_origin(request) or get_backend_url()
        pdf_url = f"{origin}/reports/{pdf_token}.pdf"
        pdf_download_url = f"{pdf_url}?download=1"

        if active_org_code:
            with get_db_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO org_exam_results (
                        org_code, student_name, email, phone, level, level_label, group_name, score_pct,
                        net_score, correct_count, wrong_count, blank_count, pdf_url, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        active_org_code,
                        report_dict["student_name"],
                        report_dict["email"],
                        report_dict["phone"],
                        report_dict["level"],
                        report_dict["level_label"],
                        report_dict["group_name"],
                        report_dict["score_pct"],
                        report_dict["net_score"],
                        report_dict["correct_count"],
                        report_dict["wrong_count"],
                        report_dict["blank_count"],
                        pdf_url,
                        created_at,
                    ),
                )
                conn.commit()

        if is_smtp_configured():
            net_str = f"{report_dict['net_score']:.2f}".rstrip("0").rstrip(".")
            # AI danışman kapalıysa doğrudan uzmana gönder; kurumsal öğrencilerde YALNIZCA kurum yetkilisine gönder
            if not data.use_ai_advisor:
                expert_pdf_bytes = generate_exam_result_pdf(report_dict, include_contact=True, translate_fn=translate_batch)
                if active_org:
                    expert_to = (active_org.get("contact_email") or "").strip()
                else:
                    expert_to = (
                        os.getenv("EXPERT_EMAIL", "").strip()
                        or os.getenv("SMTP_FROM", "").strip()
                        or os.getenv("SMTP_USER", "").strip()
                    )
                if expert_to:
                    exp_subject = (
                        f"{active_org['name']} (Kurumsal) • Sınav Sonucu ({report_dict['student_name']})"
                        if active_org
                        else f"Neş'eli Matematik • Sınav Sonucu & Uzman Talebi ({report_dict['student_name']})"
                    )
                    exp_text = (
                        f"Yeni öğrenci sınav sonucu ve uzman iletişim talebi:\n\n"
                        f"Öğrenci: {report_dict['student_name']}\n"
                        f"E-posta: {report_dict['email']}\n"
                        f"Telefon (WhatsApp): {report_dict['phone']}\n"
                        f"Takviye Talebi: {report_dict['support']}\n"
                        f"Seviye: {report_dict['level_label']}\n"
                        f"Grup: {report_dict['group_name']}\n"
                        f"Doğru: {report_dict['correct_count']} | Yanlış: {report_dict['wrong_count']} | Boş: {report_dict['blank_count']}\n"
                        f"Net: {net_str} / {report_dict['total_questions']} (%{report_dict['score_pct']})\n\n"
                        f"Detaylı PDF sınav analiz raporu ekte yer almaktadır.\n"
                        f"Çevrimiçi PDF Bağlantısı: {pdf_url}\n"
                    )
                    expert_email_sent, _ = send_email_notification(
                        expert_to,
                        exp_subject,
                        exp_text,
                        attachments=[(pdf_filename, expert_pdf_bytes, "application", "pdf")],
                    )

            student_to = report_dict["email"]
            if "@" in student_to:
                stu_subject = f"Neş'eli Matematik • Sınav Sonuç Raporun ({report_dict['level_label']})"
                stu_text = (
                    f"Merhaba {report_dict['student_name']},\n\n"
                    f"Neş'eli Matematik seviye belirleme sınavı sonuçların kaydedildi.\n\n"
                    f"Seviye: {report_dict['level_label']}\n"
                    f"Grup: {report_dict['group_name']}\n"
                    f"Doğru: {report_dict['correct_count']} | Yanlış: {report_dict['wrong_count']} | Boş: {report_dict['blank_count']}\n"
                    f"Net: {net_str} / {report_dict['total_questions']} (%{report_dict['score_pct']})\n\n"
                    f"Detaylı PDF analiz raporun bu e-postanın ekindedir.\n"
                    f"İndirme Bağlantısı: {pdf_download_url}\n\n"
                    f"Başarılar dileriz!\nNeş'eli Matematik"
                )
                student_email_sent, _ = send_email_notification(
                    student_to,
                    stu_subject,
                    stu_text,
                    attachments=[(pdf_filename, public_pdf_bytes, "application", "pdf")],
                )
    except Exception:
        pass

    exam_context = _build_advisor_exam_context(report_dict)
    report_lang = (report_dict.get("lang") or "tr").strip().lower()
    exam_context["lang"] = report_lang
    advisor_session_id = ""
    advisor_init: Optional[Dict[str, Any]] = None
    if data.use_ai_advisor:
        advisor_session_id = f"adv_{secrets.token_urlsafe(12)}"
        advisor_init = build_initial_greeting(exam_context, lang=report_lang, translate_fn=translate_batch)
        init_messages = [{"role": "assistant", "content": advisor_init["reply"]}]
        try:
            with get_db_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO advisor_sessions (
                        session_id, registration_id, student_name, email, phone, level, level_label,
                        group_name, score_pct, pdf_url, pdf_token, stage, slots_json, messages_json,
                        exam_context_json, handoff_summary, consent_given, handoff_notified, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, 0, ?, ?)
                    """,
                    (
                        advisor_session_id,
                        reg_id,
                        report_dict["student_name"],
                        report_dict["email"],
                        report_dict["phone"],
                        report_dict["level"],
                        report_dict["level_label"],
                        report_dict["group_name"],
                        report_dict["score_pct"],
                        pdf_url,
                        pdf_token,
                        advisor_init["stage"],
                        json.dumps(advisor_init["slots"], ensure_ascii=False),
                        json.dumps(init_messages, ensure_ascii=False),
                        json.dumps(exam_context, ensure_ascii=False),
                        1 if data.consent_given else 0,
                        created_at,
                        created_at,
                    ),
                )
                conn.commit()
        except Exception:
            pass

    cohort_info = None
    try:
        cohort_info = _assign_student_to_level_cohort(
            level=report_dict["level"],
            group_key=None,
            group_name=report_dict["group_name"],
            member_key=f"email:{report_dict['email'].strip().lower()}",
            student_name=report_dict["student_name"],
            email=report_dict["email"],
            phone=report_dict["phone"],
            score_pct=int(report_dict["score_pct"] or 0),
            net_score=float(report_dict["net_score"] or 0.0),
            org_code=active_org_code,
        )
    except Exception:
        cohort_info = None

    return {
        "status": "ok",
        "id": reg_id,
        "message": (
            f"Kaydın yalnızca {active_org['name']} yetkilisi ile paylaşıldı."
            if active_org
            else "Kayıt başarıyla oluşturuldu."
        ),
        "pdf_url": pdf_url,
        "pdf_download_url": pdf_download_url,
        "pdf_filename": pdf_filename,
        "pdf_token": pdf_token,
        "expert_email_sent": expert_email_sent,
        "student_email_sent": student_email_sent,
        "smtp_configured": is_smtp_configured(),
        "advisor_session_id": advisor_session_id,
        "advisor": advisor_init,
        "exam_context": exam_context,
        "cohort": cohort_info,
        "is_corporate": bool(active_org),
        "org_name": active_org["name"] if active_org else "",
    }


@app.post("/advisor/chat")
def advisor_chat(payload: AdvisorChatRequest, x_org_code: Optional[str] = Header(default=None)):
    now_iso = datetime.now(timezone.utc).isoformat()
    row = None
    try:
        with get_db_connection() as conn:
            row = conn.execute(
                "SELECT * FROM advisor_sessions WHERE session_id = ?",
                (payload.session_id,),
            ).fetchone()
    except Exception:
        row = None

    if row:
        exam_context = json.loads(row["exam_context_json"] or "{}")
        messages = json.loads(row["messages_json"] or "[]")
        prev_slots = json.loads(row["slots_json"] or "{}")
        pdf_url = row["pdf_url"] or payload.pdf_url or ""
        pdf_token = row["pdf_token"] or payload.pdf_token or ""
        email = row["email"] or payload.student_email or ""
        phone = row["phone"] or payload.student_phone or ""
        already_notified = bool(row["handoff_notified"])
    else:
        exam_context = dict(payload.exam_context or {})
        messages = [{"role": m.role, "content": m.content} for m in (payload.history or [])]
        prev_slots = dict(payload.slots or {})
        pdf_url = payload.pdf_url or ""
        pdf_token = payload.pdf_token or ""
        email = payload.student_email or ""
        phone = payload.student_phone or ""
        already_notified = False

    user_msg = payload.message.strip()
    messages.append({"role": "user", "content": user_msg})
    chat_lang = (payload.lang or exam_context.get("lang") or "tr").strip().lower()
    if chat_lang not in SUPPORTED_LANGS:
        chat_lang = "tr"

    ctx_org_code = str(exam_context.get("org_code") or x_org_code or "").strip().upper()
    chat_org = _get_active_organization(ctx_org_code) if ctx_org_code else None
    if chat_org:
        exam_context["org_code"] = chat_org["code"]
        exam_context["org_name"] = chat_org["name"]

    result = run_advisor_turn(exam_context, messages, prev_slots, lang=chat_lang, translate_fn=translate_batch)
    messages.append({"role": "assistant", "content": result["reply"]})

    handoff_whatsapp_url = ""
    expert_email_sent = False
    handoff_notified = 1 if already_notified else 0

    if result["ready_for_human"]:
        handoff_summary = result["handoff_summary"]
        handoff_whatsapp_url = _build_qualified_whatsapp_url(
            handoff_summary=handoff_summary,
            email=email,
            phone=phone,
            pdf_url=pdf_url,
            org=chat_org,
        )
        if not already_notified:
            pdf_filename = build_safe_pdf_filename(
                str(exam_context.get("student_name") or "ogrenci"),
                str(exam_context.get("level") or "sinav"),
            )
            expert_email_sent = _notify_expert_qualified_handoff(
                student_name=str(exam_context.get("student_name") or "Öğrenci"),
                email=email,
                phone=phone,
                handoff_summary=handoff_summary,
                pdf_url=pdf_url,
                pdf_token=pdf_token,
                pdf_filename=pdf_filename,
                org=chat_org,
            )
            handoff_notified = 1

    try:
        with get_db_connection() as conn:
            if row:
                conn.execute(
                    """
                    UPDATE advisor_sessions
                    SET stage = ?, slots_json = ?, messages_json = ?, handoff_summary = ?,
                        handoff_notified = ?, updated_at = ?
                    WHERE session_id = ?
                    """,
                    (
                        result["stage"],
                        json.dumps(result["slots"], ensure_ascii=False),
                        json.dumps(messages[-30:], ensure_ascii=False),
                        result["handoff_summary"],
                        handoff_notified,
                        now_iso,
                        payload.session_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO advisor_sessions (
                        session_id, registration_id, student_name, email, phone, level, level_label,
                        group_name, score_pct, pdf_url, pdf_token, stage, slots_json, messages_json,
                        exam_context_json, handoff_summary, consent_given, handoff_notified, created_at, updated_at
                    ) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                    """,
                    (
                        payload.session_id,
                        str(exam_context.get("student_name") or "Öğrenci"),
                        email,
                        phone,
                        str(exam_context.get("level") or ""),
                        str(exam_context.get("level_label") or ""),
                        str(exam_context.get("group_name") or ""),
                        int(exam_context.get("score_pct", 0) or 0),
                        pdf_url,
                        pdf_token,
                        result["stage"],
                        json.dumps(result["slots"], ensure_ascii=False),
                        json.dumps(messages[-30:], ensure_ascii=False),
                        json.dumps(exam_context, ensure_ascii=False),
                        result["handoff_summary"],
                        handoff_notified,
                        now_iso,
                        now_iso,
                    ),
                )
            conn.commit()
    except Exception:
        pass

    return {
        "session_id": payload.session_id,
        "reply": result["reply"],
        "stage": result["stage"],
        "ready_for_human": result["ready_for_human"],
        "quick_replies": result["quick_replies"],
        "slots": result["slots"],
        "handoff_summary": result["handoff_summary"],
        "handoff_whatsapp_url": handoff_whatsapp_url,
        "expert_email_sent": expert_email_sent,
        "provider": result["provider"],
    }


def require_admin_key(x_admin_key: Optional[str] = Header(default=None)) -> None:
    expected_key = os.getenv("ADMIN_NOTIFY_KEY", "").strip()
    if not expected_key or not x_admin_key or not hmac.compare_digest(x_admin_key.strip(), expected_key):
        raise HTTPException(status_code=403, detail="Yönetici anahtarı geçersiz veya tanımlı değil.")


@app.get("/advisor/leads", dependencies=[Depends(require_admin_key)])
def list_advisor_leads(
    stage: Optional[str] = Query(default=None),
):
    with get_db_connection() as conn:
        if stage:
            rows = conn.execute(
                """
                SELECT session_id, student_name, level, level_label, group_name, score_pct,
                       stage, handoff_summary, pdf_url, consent_given, exam_context_json, created_at, updated_at
                FROM advisor_sessions
                WHERE stage = ?
                ORDER BY updated_at DESC
                LIMIT 200
                """,
                (stage.strip().upper(),),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT session_id, student_name, level, level_label, group_name, score_pct,
                       stage, handoff_summary, pdf_url, consent_given, exam_context_json, created_at, updated_at
                FROM advisor_sessions
                ORDER BY updated_at DESC
                LIMIT 200
                """
            ).fetchall()

    b2c_leads = []
    for r in rows:
        item = dict(r)
        ctx_raw = item.pop("exam_context_json", "") or ""
        try:
            ctx = json.loads(ctx_raw) if ctx_raw else {}
        except Exception:
            ctx = {}
        if str(ctx.get("org_code") or "").strip():
            continue
        b2c_leads.append(item)
        if len(b2c_leads) >= 100:
            break

    return {
        "count": len(b2c_leads),
        "gemini_configured": is_gemini_configured(),
        "leads": b2c_leads,
    }


# === Yazılı Haftası Takvimi ve Öğrenci Bildirim Altyapısı ===
TR_TZ = timezone(timedelta(hours=3))
WRITTEN_EXAM_DURATION_DAYS = 21  # Her yazılı dönemi başlangıç tarihinden itibaren 21 gün aktif
WRITTEN_EXAM_PERIODS = [
    {"id": "d1y1", "term": 1, "exam_no": 1, "month": 10, "day": 15, "title_tr": "1. Dönem 1. Yazılılar"},
    {"id": "d1y2", "term": 1, "exam_no": 2, "month": 12, "day": 15, "title_tr": "1. Dönem 2. Yazılılar"},
    {"id": "d2y1", "term": 2, "exam_no": 1, "month": 3, "day": 15, "title_tr": "2. Dönem 1. Yazılılar"},
    {"id": "d2y2", "term": 2, "exam_no": 2, "month": 4, "day": 15, "title_tr": "2. Dönem 2. Yazılılar"},
]
WRITTEN_EXAM_VALID_LEVELS = (
    {f"ilkokul_{i}" for i in range(1, 5)}
    | {f"ortaokul_{i}" for i in range(5, 9)}
    | {f"lise_{i}" for i in range(9, 13)}
)
TR_MONTH_NAMES = {
    1: "Ocak",
    2: "Şubat",
    3: "Mart",
    4: "Nisan",
    5: "Mayıs",
    6: "Haziran",
    7: "Temmuz",
    8: "Ağustos",
    9: "Eylül",
    10: "Ekim",
    11: "Kasım",
    12: "Aralık",
}


class WrittenExamSubscribeRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=160)
    name: Optional[str] = Field(default="", max_length=120)
    grade: Optional[str] = Field(default="", max_length=40)


def _format_tr_date(d: date) -> str:
    return f"{d.day} {TR_MONTH_NAMES[d.month]} {d.year}"


def _format_tr_short_date(d: date) -> str:
    return f"{d.day} {TR_MONTH_NAMES[d.month]}"


def _get_turkey_today(override_iso: Optional[str] = None) -> date:
    raw = (override_iso or os.getenv("WRITTEN_EXAM_TEST_DATE", "")).strip()
    if raw:
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            pass
    return datetime.now(TR_TZ).date()


def _build_period_window(period: dict, year: int) -> dict:
    start_d = date(year, period["month"], period["day"])
    end_d = start_d + timedelta(days=WRITTEN_EXAM_DURATION_DAYS - 1)
    return {
        "id": period["id"],
        "cycle_key": f"{year}_{period['id']}",
        "term": period["term"],
        "exam_no": period["exam_no"],
        "title_tr": period["title_tr"],
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "start_label_tr": _format_tr_short_date(start_d),
        "end_label_tr": _format_tr_short_date(end_d),
        "range_label_tr": f"{_format_tr_short_date(start_d)} – {_format_tr_short_date(end_d)}",
        "_start": start_d,
        "_end": end_d,
    }


def is_smtp_configured() -> bool:
    return bool(
        os.getenv("SMTP_HOST", "").strip()
        and os.getenv("SMTP_USER", "").strip()
        and os.getenv("SMTP_PASSWORD", "").strip()
    )


def get_written_exam_status(target_date: Optional[date] = None) -> dict:
    today = target_date or _get_turkey_today()

    # Yıl geçişini (15 Aralık - 4 Ocak) doğru kapsamak için y-1, y ve y+1 pencerelerini tara
    candidates = []
    for y in (today.year - 1, today.year, today.year + 1):
        for p in WRITTEN_EXAM_PERIODS:
            candidates.append(_build_period_window(p, y))
    candidates.sort(key=lambda item: item["_start"])

    active_item = None
    next_item = None
    for item in candidates:
        if item["_start"] <= today <= item["_end"]:
            active_item = item
            break
    for item in candidates:
        if item["_start"] > today:
            next_item = item
            break

    # Akademik takvim yılı: 2. Dönem 2. Yazılı 5 Mayıs'ta biter; sonrasında yeni eğitim yılı gösterilir
    may_end = date(today.year, 4, 15) + timedelta(days=WRITTEN_EXAM_DURATION_DAYS - 1)
    acad_start_year = today.year if today > may_end else today.year - 1

    schedule = []
    for p in WRITTEN_EXAM_PERIODS:
        p_year = acad_start_year if p["term"] == 1 else acad_start_year + 1
        w = _build_period_window(p, p_year)
        if w["_start"] <= today <= w["_end"]:
            st = "active"
            days_left = (w["_end"] - today).days + 1
            days_until = 0
        elif today < w["_start"]:
            st = "upcoming"
            days_left = 0
            days_until = (w["_start"] - today).days
        else:
            st = "past"
            days_left = 0
            days_until = 0
        schedule.append(
            {
                "id": w["id"],
                "cycle_key": w["cycle_key"],
                "term": w["term"],
                "exam_no": w["exam_no"],
                "title_tr": w["title_tr"],
                "start_date": w["start_date"],
                "end_date": w["end_date"],
                "start_label_tr": w["start_label_tr"],
                "end_label_tr": w["end_label_tr"],
                "range_label_tr": w["range_label_tr"],
                "status": st,
                "days_remaining": days_left,
                "days_until": days_until,
            }
        )

    def _public_period(item: Optional[dict], is_active_flag: bool) -> Optional[dict]:
        if not item:
            return None
        return {
            "id": item["id"],
            "cycle_key": item["cycle_key"],
            "term": item["term"],
            "exam_no": item["exam_no"],
            "title_tr": item["title_tr"],
            "start_date": item["start_date"],
            "end_date": item["end_date"],
            "start_label_tr": item["start_label_tr"],
            "end_label_tr": item["end_label_tr"],
            "range_label_tr": item["range_label_tr"],
            "days_remaining": (item["_end"] - today).days + 1 if is_active_flag else 0,
            "days_until": 0 if is_active_flag else (item["_start"] - today).days,
        }

    active_pub = _public_period(active_item, True)
    next_pub = _public_period(next_item, False)

    if active_pub:
        days_rem = active_pub["days_remaining"]
        rem_txt = "Bugün son gün!" if days_rem == 1 else f"Bitmesine {days_rem} gün kaldı."
        student_title = f"📝 {active_pub['title_tr']} Aktif!"
        student_message = (
            f"{active_pub['title_tr']} dönemi aktif! "
            f"{active_pub['range_label_tr']} tarihleri arasında yazılıya hazırlık sınavına katılabilirsin. {rem_txt}"
        )
    else:
        student_title = "⏳ Yazılı Haftası Şu An Aktif Değil"
        if next_pub:
            days_u = next_pub["days_until"]
            student_message = (
                f"Yazılı Haftası şu an pasif durumda. Bir sonraki dönem: {next_pub['title_tr']} — "
                f"{_format_tr_date(date.fromisoformat(next_pub['start_date']))} tarihinde başlayacak "
                f"({days_u} gün kaldı) ve {WRITTEN_EXAM_DURATION_DAYS} gün boyunca aktif kalacak."
            )
        else:
            student_message = "Yazılı Haftası şu an aktif değil."

    return {
        "is_active": active_pub is not None,
        "duration_days": WRITTEN_EXAM_DURATION_DAYS,
        "today": today.isoformat(),
        "today_label_tr": _format_tr_date(today),
        "academic_year": f"{acad_start_year}-{acad_start_year + 1}",
        "active_period": active_pub,
        "next_period": next_pub,
        "schedule": schedule,
        "student_title": student_title,
        "student_message": student_message,
        "smtp_configured": is_smtp_configured(),
    }


def send_email_notification(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str] = None,
    attachments: Optional[List[Tuple[str, bytes, str, str]]] = None,
):
    """SMTP yapılandırılmışsa e-posta (ve varsa ek dosya) gönderir; yapılandırılmamışsa güvenli şekilde bilgi döner."""
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    if not (host and user and password):
        return False, "SMTP ayarları (.env) henüz yapılandırılmadı."

    port = int(os.getenv("SMTP_PORT", "587") or "587")
    from_addr = os.getenv("SMTP_FROM", "").strip() or user
    use_tls = os.getenv("SMTP_USE_TLS", "true").strip().lower() not in {"0", "false", "no"}

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_email
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype="html")
    if attachments:
        for filename, content_bytes, maintype, subtype in attachments:
            msg.add_attachment(
                content_bytes,
                maintype=maintype,
                subtype=subtype,
                filename=filename,
            )

    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=12) as server:
                server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=12) as server:
                server.ehlo()
                if use_tls:
                    server.starttls()
                    server.ehlo()
                server.login(user, password)
                server.send_message(msg)
        return True, "E-posta başarıyla gönderildi."
    except Exception:
        return False, "SMTP gönderim hatası oluştu."


def _build_written_exam_email(status_info: dict, student_name: str = "") -> tuple:
    greeting = f"Merhaba {student_name}," if student_name else "Merhaba Sevgili Öğrenci,"
    subject = f"Neş'eli Matematik • {status_info['student_title']}"
    schedule_lines = "\n".join(
        f"  • {item['title_tr']}: {item['range_label_tr']} ({WRITTEN_EXAM_DURATION_DAYS} gün)"
        for item in status_info["schedule"]
    )
    frontend_url = get_frontend_url()
    body_text = (
        f"{greeting}\n\n"
        f"{status_info['student_message']}\n\n"
        f"Yazılı Haftası Takvimi ({status_info['academic_year']}):\n"
        f"{schedule_lines}\n\n"
        f"Sınava ulaşmak için: {frontend_url}/index.html\n\n"
        f"Başarılar dileriz!\nNeş'eli Matematik"
    )
    schedule_html = "".join(
        f"<li style='margin:6px 0;'><strong>{item['title_tr']}</strong>: {item['range_label_tr']}"
        + (" <span style='color:#15803D;font-weight:700;'>(AKTİF)</span>" if item["status"] == "active" else "")
        + "</li>"
        for item in status_info["schedule"]
    )
    body_html = (
        f"<div style='font-family:Segoe UI,Arial,sans-serif;max-width:560px;margin:0 auto;color:#153A63;'>"
        f"<div style='background:linear-gradient(135deg,#153A63,#2B6296);color:#fff;padding:18px 22px;border-radius:12px 12px 0 0;'>"
        f"<h2 style='margin:0;font-size:19px;'>Neş'eli Matematik • Yazılı Haftası</h2>"
        f"</div>"
        f"<div style='border:1px solid #D9E4F0;border-top:none;padding:20px 22px;border-radius:0 0 12px 12px;background:#fff;'>"
        f"<p>{greeting}</p>"
        f"<p style='font-size:15px;line-height:1.6;'><strong>{status_info['student_message']}</strong></p>"
        f"<h3 style='font-size:14px;margin:18px 0 8px;'>📅 {status_info['academic_year']} Yazılı Takvimi</h3>"
        f"<ul style='padding-left:18px;font-size:14px;'>{schedule_html}</ul>"
        f"<p style='margin-top:20px;'><a href='{frontend_url}/index.html' "
        f"style='display:inline-block;background:#B31217;color:#fff;text-decoration:none;padding:10px 20px;border-radius:8px;font-weight:700;'>"
        f"Neş'eli Matematik'e Git →</a></p>"
        f"</div></div>"
    )
    return subject, body_text, body_html


def _dispatch_email_async(to_email: str, student_name: str, period_key: str, status_info: dict, user_id: Optional[int] = None):
    def _worker():
        subject, body_text, body_html = _build_written_exam_email(status_info, student_name)
        sent, detail = send_email_notification(to_email, subject, body_text, body_html)
        now_iso = datetime.now(timezone.utc).isoformat()
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO student_notifications
                    (user_id, email, period_key, title, message, channel, status, is_read, created_at)
                VALUES (?, ?, ?, ?, ?, 'email', ?, 1, ?)
                """,
                (
                    user_id,
                    to_email,
                    period_key,
                    status_info["student_title"],
                    f"{status_info['student_message']} ({detail})",
                    "sent" if sent else "failed",
                    now_iso,
                ),
            )
            conn.commit()

    threading.Thread(target=_worker, daemon=True).start()


def ensure_student_period_notification(user: dict, status_info: dict) -> None:
    """Giriş yapmış öğrenci için mevcut yazılı haftası durum bildirimini oluşturur (tekrarsız)."""
    if status_info["is_active"] and status_info["active_period"]:
        p_key = f"active:{status_info['active_period']['cycle_key']}"
    elif status_info["next_period"]:
        p_key = f"upcoming:{status_info['next_period']['cycle_key']}"
    else:
        return

    now_iso = datetime.now(timezone.utc).isoformat()
    should_send_email = False
    with get_db_connection() as conn:
        exists_in_app = conn.execute(
            """
            SELECT id FROM student_notifications
            WHERE user_id = ? AND period_key = ? AND channel = 'in_app'
            """,
            (user["id"], p_key),
        ).fetchone()
        if not exists_in_app:
            conn.execute(
                """
                INSERT INTO student_notifications
                    (user_id, email, period_key, title, message, channel, status, is_read, created_at)
                VALUES (?, ?, ?, ?, ?, 'in_app', 'sent', 0, ?)
                """,
                (
                    user["id"],
                    user["email"],
                    p_key,
                    status_info["student_title"],
                    status_info["student_message"],
                    now_iso,
                ),
            )
            conn.commit()

        # Yazılı haftası aktifse ve SMTP yapılandırılmışsa öğrenciye bir kez e-posta da gönder
        if status_info["is_active"] and is_smtp_configured():
            exists_email = conn.execute(
                """
                SELECT id FROM student_notifications
                WHERE LOWER(email) = ? AND period_key = ? AND channel = 'email'
                """,
                (user["email"].strip().lower(), p_key),
            ).fetchone()
            if not exists_email:
                should_send_email = True

    if should_send_email:
        _dispatch_email_async(user["email"], user["name"], p_key, status_info, user_id=user["id"])


def get_user_notifications(user_id: int) -> List[dict]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, period_key, title, message, channel, status, is_read, created_at
            FROM student_notifications
            WHERE user_id = ? AND channel = 'in_app'
            ORDER BY id DESC
            LIMIT 20
            """,
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/written-exams/status")
def written_exams_status(user: Optional[dict] = Depends(get_optional_user)):
    status_info = get_written_exam_status()
    notifications = []
    unread_count = 0
    if user:
        ensure_student_period_notification(user, status_info)
        notifications = get_user_notifications(user["id"])
        unread_count = sum(1 for n in notifications if not n["is_read"])
    return {
        **status_info,
        "notifications": notifications,
        "unread_count": unread_count,
    }


@app.get("/written-exams/questions/{level}")
def get_written_exam_questions(
    level: str,
    lang: str = Query(default="tr"),
    user: Optional[dict] = Depends(get_optional_user),
    x_org_code: Optional[str] = Header(default=None),
):
    status_info = get_written_exam_status()
    if not status_info["is_active"] or not status_info["active_period"]:
        raise HTTPException(status_code=403, detail=status_info["student_message"])

    clean_level = (level or "").strip().lower()
    if clean_level not in WRITTEN_EXAM_VALID_LEVELS:
        raise HTTPException(status_code=400, detail="Yazılı haftası için geçerli bir okul sınıfı seçiniz (1–12. sınıf).")

    period = status_info["active_period"]
    exam_key = f"yazili_{period['cycle_key']}_{clean_level}"

    is_pro = _enforce_exam_paywall_if_needed(user, x_org_code)

    if user and not is_pro:
        prev = has_attempted_level(user["id"], exam_key)
        if prev:
            raise HTTPException(
                status_code=403,
                detail=(
                    f"{period['title_tr']} sınavına bu sınıf için daha önce girdiniz "
                    f"(Net: {prev['net_score']}, %{prev['score_pct']})."
                ),
            )

    data = load_questions()
    if clean_level not in data:
        raise HTTPException(status_code=404, detail="Bu sınıf için soru bulunamadı.")

    easy = data[clean_level].get("kolay", [])
    medium = data[clean_level].get("orta", [])
    hard = data[clean_level].get("zor", [])

    total_count = 20
    easy_count = 8
    medium_count = 7
    hard_count = total_count - easy_count - medium_count

    selected_questions = []
    for q in random.sample(easy, min(len(easy), easy_count)):
        selected_questions.append({**q, "difficulty": "kolay"})
    for q in random.sample(medium, min(len(medium), medium_count)):
        selected_questions.append({**q, "difficulty": "orta"})
    for q in random.sample(hard, min(len(hard), hard_count)):
        selected_questions.append({**q, "difficulty": "zor"})

    random.shuffle(selected_questions)
    rules = get_level_rules(clean_level)
    return {
        "period": period,
        "exam_key": exam_key,
        "level": clean_level,
        "questions": translate_question_list(selected_questions, lang, rules=rules, level=clean_level),
    }


@app.post("/written-exams/subscribe")
def subscribe_written_exam_notifications(
    payload: WrittenExamSubscribeRequest,
    user: Optional[dict] = Depends(get_optional_user),
):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Geçerli bir e-posta adresi giriniz.")

    name = (payload.name or (user["name"] if user else "")).strip()
    grade = (payload.grade or "").strip()
    now_iso = datetime.now(timezone.utc).isoformat()
    status_info = get_written_exam_status()

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO written_exam_subscribers (name, email, grade, subscribed_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET
                name = CASE WHEN excluded.name != '' THEN excluded.name ELSE written_exam_subscribers.name END,
                grade = CASE WHEN excluded.grade != '' THEN excluded.grade ELSE written_exam_subscribers.grade END,
                subscribed_at = excluded.subscribed_at
            """,
            (name, email, grade, now_iso),
        )
        conn.commit()

    p_key = (
        f"active:{status_info['active_period']['cycle_key']}"
        if status_info["is_active"] and status_info["active_period"]
        else f"upcoming:{status_info['next_period']['cycle_key']}" if status_info["next_period"] else "general"
    )

    email_sent = False
    smtp_ready = is_smtp_configured()
    if smtp_ready:
        subject, body_text, body_html = _build_written_exam_email(status_info, name)
        email_sent, detail = send_email_notification(email, subject, body_text, body_html)
        rec_status = "sent" if email_sent else "failed"
    else:
        detail = "SMTP ayarları (.env) tanımlandığında e-posta gönderimi otomatik başlayacaktır."
        rec_status = "queued"

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO student_notifications
                (user_id, email, period_key, title, message, channel, status, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, 'email', ?, 1, ?)
            """,
            (
                user["id"] if user else None,
                email,
                p_key,
                status_info["student_title"],
                status_info["student_message"],
                rec_status,
                now_iso,
            ),
        )
        conn.commit()

    return {
        "status": "ok",
        "email": email,
        "email_sent": email_sent,
        "smtp_configured": smtp_ready,
        "detail": detail,
        "student_message": status_info["student_message"],
    }


@app.post("/written-exams/notify-all", dependencies=[Depends(require_admin_key)])
def notify_all_students_written_exam():
    """Kayıtlı tüm öğrenci ve abonelere mevcut yazılı haftası durum e-postasını ve Web Push bildirimini gönderir."""

    status_info = get_written_exam_status()
    p_key = (
        f"active:{status_info['active_period']['cycle_key']}"
        if status_info["is_active"] and status_info["active_period"]
        else f"upcoming:{status_info['next_period']['cycle_key']}" if status_info["next_period"] else "general"
    )

    recipients: Dict[str, dict] = {}
    with get_db_connection() as conn:
        for r in conn.execute("SELECT id, name, email FROM users").fetchall():
            em = r["email"].strip().lower()
            recipients[em] = {"user_id": r["id"], "name": r["name"], "email": em}
        for r in conn.execute("SELECT name, email FROM written_exam_subscribers").fetchall():
            em = r["email"].strip().lower()
            if em not in recipients:
                recipients[em] = {"user_id": None, "name": r["name"] or "", "email": em}
        already = {
            row["email"].strip().lower()
            for row in conn.execute(
                "SELECT email FROM student_notifications WHERE period_key = ? AND channel = 'email' AND status = 'sent'",
                (p_key,),
            ).fetchall()
            if row["email"]
        }

    smtp_ready = is_smtp_configured()
    sent_count = 0
    failed_count = 0
    skipped_count = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    for em, info in recipients.items():
        if em in already:
            skipped_count += 1
            continue
        if not smtp_ready:
            continue
        subject, body_text, body_html = _build_written_exam_email(status_info, info["name"])
        ok, _ = send_email_notification(em, subject, body_text, body_html)
        if ok:
            sent_count += 1
        else:
            failed_count += 1
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO student_notifications
                    (user_id, email, period_key, title, message, channel, status, is_read, created_at)
                VALUES (?, ?, ?, ?, ?, 'email', ?, 1, ?)
                """,
                (
                    info["user_id"],
                    em,
                    p_key,
                    status_info["student_title"],
                    status_info["student_message"],
                    "sent" if ok else "failed",
                    now_iso,
                ),
            )
            conn.commit()

    # Aktif yazılı dönemi için Web Push ekran bildirimi abonelerine de gönder
    push_summary = {"push_sent": 0, "push_failed": 0, "expired_removed": 0}
    try:
        with get_db_connection() as conn:
            sub_rows = conn.execute(
                "SELECT id, user_id, endpoint, p256dh, auth FROM push_subscriptions WHERE is_active = 1"
            ).fetchall()
        if sub_rows:
            push_summary = _dispatch_web_push_rows(
                sub_rows,
                title=status_info["student_title"],
                body=status_info["student_message"],
                url="./index.html",
                tag=f"written-{p_key}",
            )
    except Exception:
        pass

    return {
        "status": "ok",
        "period_key": p_key,
        "smtp_configured": smtp_ready,
        "total_recipients": len(recipients),
        "sent": sent_count,
        "failed": failed_count,
        "skipped_already_notified": skipped_count,
        "push_sent": push_summary["push_sent"],
        "push_failed": push_summary["push_failed"],
        "push_expired_removed": push_summary["expired_removed"],
    }


# === Üyelere Ekran Bildirimi (Web Push / VAPID + Uygulama İçi Bildirim Merkezi) ===
class PushSubscriptionKeys(BaseModel):
    p256dh: str = Field(..., min_length=10, max_length=256)
    auth: str = Field(..., min_length=8, max_length=128)


class PushSubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=12, max_length=1200)
    keys: PushSubscriptionKeys
    lang: Optional[str] = Field(default="tr", max_length=10)
    user_agent: Optional[str] = Field(default="", max_length=300)


class PushUnsubscribeRequest(BaseModel):
    endpoint: Optional[str] = Field(default=None, max_length=1200)


class AdminPushBroadcastRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    message: str = Field(..., min_length=2, max_length=500)
    url: Optional[str] = Field(default="./index.html", max_length=400)
    tag: Optional[str] = Field(default="neseli-broadcast", max_length=64)
    user_id: Optional[int] = Field(default=None, ge=1)
    level: Optional[str] = Field(default=None, max_length=60)
    bypass_quiet_hours: bool = Field(default=False)


_VAPID_CACHE: Optional[Dict[str, str]] = None


def _load_app_setting(key: str) -> Optional[str]:
    try:
        with get_db_connection() as conn:
            row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else None
    except Exception:
        return None


def _save_app_setting(key: str, value: str) -> None:
    with get_db_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)",
            (key, value),
        )
        conn.commit()


def _get_vapid_config() -> Dict[str, str]:
    global _VAPID_CACHE
    if _VAPID_CACHE is not None:
        return _VAPID_CACHE
    _VAPID_CACHE = resolve_vapid_keys(_load_app_setting, _save_app_setting)
    return _VAPID_CACHE


def _dispatch_web_push_rows(
    sub_rows: List[Any],
    title: str,
    body: str,
    url: str = "./index.html",
    tag: str = "neseli-notification",
) -> Dict[str, int]:
    if not sub_rows:
        return {"push_sent": 0, "push_failed": 0, "expired_removed": 0}
    vapid = _get_vapid_config()
    priv = vapid.get("private_key", "")
    subj = vapid.get("subject", "mailto:bilgi@neselimatematik.com")

    def _send_one(row: Any) -> Tuple[int, bool, bool]:
        ok, expired, _ = send_web_push_message(
            endpoint=row["endpoint"],
            p256dh=row["p256dh"],
            auth=row["auth"],
            title=title,
            body=body,
            url=url,
            tag=tag,
            vapid_private_key=priv,
            vapid_subject=subj,
        )
        return int(row["id"]), ok, expired

    sent = 0
    failed = 0
    expired_ids: List[int] = []
    with ThreadPoolExecutor(max_workers=min(6, len(sub_rows))) as pool:
        for sub_id, ok, expired in pool.map(_send_one, sub_rows):
            if ok:
                sent += 1
            else:
                failed += 1
                if expired:
                    expired_ids.append(sub_id)

    if expired_ids:
        try:
            with get_db_connection() as conn:
                conn.executemany("DELETE FROM push_subscriptions WHERE id = ?", [(sid,) for sid in expired_ids])
                conn.commit()
        except Exception:
            pass

    return {"push_sent": sent, "push_failed": failed, "expired_removed": len(expired_ids)}


@app.get("/notifications/push/vapid-public-key")
def get_push_vapid_public_key():
    vapid = _get_vapid_config()
    return {
        "configured": bool(vapid.get("public_key") and vapid.get("private_key")),
        "public_key": vapid.get("public_key", ""),
        "subject": vapid.get("subject", ""),
    }


@app.get("/notifications/push/status")
def get_member_push_status(user: dict = Depends(require_user)):
    vapid = _get_vapid_config()
    status_info = get_written_exam_status()
    ensure_student_period_notification(user, status_info)
    notifications = get_user_notifications(user["id"])
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM push_subscriptions WHERE user_id = ? AND is_active = 1",
            (user["id"],),
        ).fetchone()
        device_count = int(row["cnt"] if row else 0)
    return {
        "subscribed": device_count > 0,
        "device_count": device_count,
        "vapid_configured": bool(vapid.get("public_key") and vapid.get("private_key")),
        "notifications": notifications,
        "unread_count": sum(1 for n in notifications if not n["is_read"]),
    }


@app.post("/notifications/push/subscribe")
def subscribe_member_push(payload: PushSubscribeRequest, user: dict = Depends(require_user)):
    endpoint = payload.endpoint.strip()
    if not (endpoint.startswith("https://") or endpoint.startswith("http://localhost")):
        raise HTTPException(status_code=400, detail="Geçersiz bildirim uç noktası (HTTPS gereklidir).")

    now_iso = datetime.now(timezone.utc).isoformat()
    lang = (payload.lang or "tr").strip().lower()[:10]
    ua = (payload.user_agent or "").strip()[:300]

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO push_subscriptions
                (user_id, endpoint, p256dh, auth, user_agent, lang, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
            ON CONFLICT(endpoint) DO UPDATE SET
                user_id = excluded.user_id,
                p256dh = excluded.p256dh,
                auth = excluded.auth,
                user_agent = excluded.user_agent,
                lang = excluded.lang,
                is_active = 1,
                updated_at = excluded.updated_at
            """,
            (user["id"], endpoint, payload.keys.p256dh.strip(), payload.keys.auth.strip(), ua, lang, now_iso, now_iso),
        )
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM push_subscriptions WHERE user_id = ? AND is_active = 1",
            (user["id"],),
        ).fetchone()
        conn.commit()
        device_count = int(row["cnt"] if row else 1)

    return {
        "status": "ok",
        "subscribed": True,
        "device_count": device_count,
        "message": "Ekran bildirimleri bu cihazda etkinleştirildi.",
    }


@app.post("/notifications/push/unsubscribe")
def unsubscribe_member_push(payload: PushUnsubscribeRequest, user: dict = Depends(require_user)):
    with get_db_connection() as conn:
        if payload.endpoint and payload.endpoint.strip():
            conn.execute(
                "DELETE FROM push_subscriptions WHERE user_id = ? AND endpoint = ?",
                (user["id"], payload.endpoint.strip()),
            )
        else:
            conn.execute("DELETE FROM push_subscriptions WHERE user_id = ?", (user["id"],))
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM push_subscriptions WHERE user_id = ? AND is_active = 1",
            (user["id"],),
        ).fetchone()
        conn.commit()
        device_count = int(row["cnt"] if row else 0)

    return {
        "status": "ok",
        "subscribed": device_count > 0,
        "device_count": device_count,
        "message": "Ekran bildirimleri kapatıldı.",
    }


@app.post("/notifications/push/test")
def send_member_self_test_push(user: dict = Depends(require_user)):
    now_iso = datetime.now(timezone.utc).isoformat()
    first_name = (user.get("name") or "Öğrenci").split()[0]
    title = "Neş'eli Matematik • Ekran Bildirimi Aktif 🔔"
    body = f"Harika {first_name}! Yazılı haftası, yeni denemeler ve çalışma hatırlatmaları artık ekranına gelecek."

    with get_db_connection() as conn:
        sub_rows = conn.execute(
            "SELECT id, user_id, endpoint, p256dh, auth FROM push_subscriptions WHERE user_id = ? AND is_active = 1",
            (user["id"],),
        ).fetchall()
        conn.execute(
            """
            INSERT INTO student_notifications
                (user_id, email, period_key, title, message, channel, status, is_read, created_at)
            VALUES (?, ?, 'push_test', ?, ?, 'in_app', 'sent', 0, ?)
            """,
            (user["id"], user.get("email"), title, body, now_iso),
        )
        conn.commit()

    stats = _dispatch_web_push_rows(
        sub_rows,
        title=title,
        body=body,
        url="./index.html",
        tag="neseli-self-test",
    )
    return {
        "status": "ok",
        "title": title,
        "body": body,
        "devices_targeted": len(sub_rows),
        **stats,
    }


@app.post("/notifications/push/send", dependencies=[Depends(require_admin_key)])
def admin_broadcast_screen_notification(
    payload: AdminPushBroadcastRequest,
):
    if not payload.bypass_quiet_hours and not is_within_tr_notification_window():
        raise HTTPException(
            status_code=409,
            detail="KVKK/İletişim kuralı gereği toplu ekran bildirimleri TR 09:00-20:00 aralığında gönderilir (acil gönderim için bypass_quiet_hours=true kullanın).",
        )

    title = payload.title.strip()
    message = payload.message.strip()
    target_url = (payload.url or "./index.html").strip()
    tag = (payload.tag or "neseli-broadcast").strip()
    now_iso = datetime.now(timezone.utc).isoformat()
    period_key = f"broadcast_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

    with get_db_connection() as conn:
        if payload.user_id:
            target_users = conn.execute(
                "SELECT id, email FROM users WHERE id = ?",
                (payload.user_id,),
            ).fetchall()
        elif payload.level and payload.level.strip():
            target_users = conn.execute(
                """
                SELECT DISTINCT u.id, u.email
                FROM users u
                INNER JOIN exam_attempts ea ON ea.user_id = u.id
                WHERE ea.level = ?
                """,
                (payload.level.strip(),),
            ).fetchall()
        else:
            target_users = conn.execute("SELECT id, email FROM users").fetchall()

        user_ids = [int(u["id"]) for u in target_users]
        for u in target_users:
            conn.execute(
                """
                INSERT INTO student_notifications
                    (user_id, email, period_key, title, message, channel, status, is_read, created_at)
                VALUES (?, ?, ?, ?, ?, 'in_app', 'sent', 0, ?)
                """,
                (u["id"], u["email"], period_key, title, message, now_iso),
            )
        conn.commit()

        if user_ids:
            placeholders = ",".join("?" for _ in user_ids)
            sub_rows = conn.execute(
                f"SELECT id, user_id, endpoint, p256dh, auth FROM push_subscriptions WHERE is_active = 1 AND user_id IN ({placeholders})",
                user_ids,
            ).fetchall()
        else:
            sub_rows = []

    push_stats = _dispatch_web_push_rows(
        sub_rows,
        title=title,
        body=message,
        url=target_url,
        tag=tag,
    )

    return {
        "status": "ok",
        "period_key": period_key,
        "target_users": len(user_ids),
        "in_app_saved": len(user_ids),
        "devices_targeted": len(sub_rows),
        **push_stats,
    }


@app.get("/notifications/my")
def my_notifications(user: dict = Depends(require_user)):
    status_info = get_written_exam_status()
    ensure_student_period_notification(user, status_info)
    notifications = get_user_notifications(user["id"])
    return {
        "notifications": notifications,
        "unread_count": sum(1 for n in notifications if not n["is_read"]),
    }


@app.post("/notifications/read-all")
def mark_all_notifications_read(user: dict = Depends(require_user)):
    with get_db_connection() as conn:
        conn.execute(
            "UPDATE student_notifications SET is_read = 1 WHERE user_id = ? AND channel = 'in_app'",
            (user["id"],),
        )
        conn.commit()
    return {"status": "ok"}


# === Google Play TWA (Digital Asset Links) & Neş'eli Pro Ödeme Altyapısı (GVK 20/B) ===
PRO_PLANS_CATALOG = [
    {
        "sku": "neseli_pro_yearly",
        "title": "Neş'eli Pro • İlk Yıl Özel",
        "original_price_try": 1990,
        "price_try": 990,
        "period_label": "/ ilk yıl",
        "intro_note": "İlk yıla özel %50 indirim (aylık 82,5 ₺) • Sonraki yıl 1.990 ₺, istediğin an iptal",
        "billing_type": "subscription",
        "duration_days": 365,
        "badge": "İlk Yıla Özel %50 İndirim",
        "featured": True,
        "features": [
            "12 ay sınırsız soru-çözüm A4 PDF analizi",
            "4 dönem MEB ortak Yazılı Haftası provaları",
            "Tüm sınıf düzeyleri + LGS / TYT / AYT erişimi",
            "Öncelikli ekran bildirimi & 1 ücretsiz deneme dersi önceliği",
        ],
    },
    {
        "sku": "neseli_pro_monthly",
        "title": "Neş'eli Pro • Aylık",
        "original_price_try": 249,
        "price_try": 129,
        "period_label": "/ ay",
        "intro_note": "İlk yıla özel lansman fiyatı • Dilediğin ay tek dokunuşla iptal",
        "billing_type": "subscription",
        "duration_days": 30,
        "badge": "Lansman Fiyatı",
        "featured": False,
        "features": [
            "Sınırsız detaylı soru-çözüm A4 PDF analizi",
            "4 dönem MEB ortak Yazılı Haftası provaları",
            "Sınırsız tekrar testi & zorluk gelişim takibi",
            "Öncelikli ekran bildirimi & AI çalışma planı",
        ],
    },
    {
        "sku": "neseli_single_pdf",
        "title": "Tek Sınav Detaylı Paket",
        "original_price_try": 99,
        "price_try": 49,
        "period_label": "tek seferlik",
        "intro_note": "İlk yıla özel deneme fiyatı • Abonelik yok",
        "billing_type": "one_time",
        "duration_days": 3650,
        "badge": "Hızlı Başlangıç",
        "featured": False,
        "features": [
            "Tam soru-bazlı PDF sınav analiz raporu",
            "Aktif yazılı dönemi deneme sınavı erişimi",
        ],
    },
]
PRO_PLAN_BY_SKU = {p["sku"]: p for p in PRO_PLANS_CATALOG}


class GooglePlayVerifyRequest(BaseModel):
    sku: str = Field(..., min_length=3, max_length=80)
    purchase_token: str = Field(..., min_length=8, max_length=600)
    source: Optional[str] = Field(default="digital_goods_api", max_length=40)


class RedeemProCodeRequest(BaseModel):
    code: str = Field(..., min_length=4, max_length=48)


class AdminCreateProCodeRequest(BaseModel):
    code: Optional[str] = Field(default=None, max_length=48)
    sku: str = Field(default="neseli_pro_monthly", max_length=80)
    days: int = Field(default=30, ge=1, le=3650)
    max_uses: int = Field(default=1, ge=1, le=1000)


def _is_paywall_enforced() -> bool:
    return os.getenv("PAYWALL_ENFORCED", "false").strip().lower() in {"1", "true", "yes"}


def _get_user_active_entitlements(user_id: int) -> List[Dict[str, Any]]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, sku, provider, status, expires_at, created_at
            FROM user_entitlements
            WHERE user_id = ? AND status = 'active'
            ORDER BY id DESC
            """,
            (user_id,),
        ).fetchall()
    active: List[Dict[str, Any]] = []
    for r in rows:
        exp = r["expires_at"]
        if exp and exp < now_iso:
            continue
        active.append(dict(r))
    return active


@app.get("/.well-known/assetlinks.json")
def get_android_assetlinks():
    pkg = os.getenv("ANDROID_APP_PACKAGE", "com.neselimatematik.app").strip() or "com.neselimatematik.app"
    raw_fps = os.getenv("ANDROID_SHA256_CERT_FINGERPRINT", "").strip()
    fingerprints = [fp.strip() for fp in raw_fps.split(",") if fp.strip()]
    if not fingerprints:
        return []
    return [
        {
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {
                "namespace": "android_app",
                "package_name": pkg,
                "sha256_cert_fingerprints": fingerprints,
            },
        }
    ]


@app.get("/billing/plans")
def get_billing_plans(
    lang: str = Query(default="tr"),
    user: Optional[dict] = Depends(get_optional_user),
):
    entitlements = _get_user_active_entitlements(user["id"]) if user else []
    safe_lang = (lang or "tr").strip().lower()
    if safe_lang not in SUPPORTED_LANGS:
        safe_lang = "tr"

    plans_out = PRO_PLANS_CATALOG
    if safe_lang != "tr":
        texts_to_tr: List[str] = []
        for p in PRO_PLANS_CATALOG:
            for k in ("title", "badge", "period_label", "intro_note"):
                val = p.get(k)
                if val:
                    texts_to_tr.append(str(val))
            for f in p.get("features") or []:
                if f:
                    texts_to_tr.append(str(f))
        tmap = translate_batch(texts_to_tr, safe_lang)
        plans_out = []
        for p in PRO_PLANS_CATALOG:
            np = dict(p)
            for k in ("title", "badge", "period_label", "intro_note"):
                if np.get(k):
                    np[k] = tmap.get(str(np[k]), np[k])
            if np.get("features"):
                np["features"] = [tmap.get(str(f), f) for f in np["features"]]
            plans_out.append(np)

    return {
        "currency": "TRY",
        "tax_model": "Google Play Billing (GVK 20/B uyumlu)",
        "paywall_enforced": _is_paywall_enforced(),
        "google_play_url": os.getenv("GOOGLE_PLAY_URL", "").strip(),
        "android_package": os.getenv("ANDROID_APP_PACKAGE", "com.neselimatematik.app").strip(),
        "is_pro": len(entitlements) > 0,
        "active_entitlements": entitlements,
        "plans": plans_out,
        "lang": safe_lang,
    }


@app.get("/billing/me")
def get_my_billing_status(user: dict = Depends(require_user)):
    entitlements = _get_user_active_entitlements(user["id"])
    return {
        "is_pro": len(entitlements) > 0,
        "paywall_enforced": _is_paywall_enforced(),
        "active_entitlements": entitlements,
    }


@app.post("/billing/google-play/verify")
def verify_google_play_purchase(payload: GooglePlayVerifyRequest, user: dict = Depends(require_user)):
    sku = payload.sku.strip()
    if sku not in PRO_PLAN_BY_SKU:
        raise HTTPException(status_code=400, detail="Geçersiz paket kodu (SKU).")

    plan = PRO_PLAN_BY_SKU[sku]
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    expires_iso = (now + timedelta(days=int(plan["duration_days"]))).isoformat()
    token = payload.purchase_token.strip()

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO user_entitlements
                (user_id, sku, provider, purchase_token, status, expires_at, created_at, updated_at)
            VALUES (?, ?, 'google_play', ?, 'active', ?, ?, ?)
            ON CONFLICT(purchase_token) DO UPDATE SET
                user_id = excluded.user_id,
                sku = excluded.sku,
                status = 'active',
                expires_at = excluded.expires_at,
                updated_at = excluded.updated_at
            """,
            (user["id"], sku, token, expires_iso, now_iso, now_iso),
        )
        conn.commit()

    entitlements = _get_user_active_entitlements(user["id"])
    return {
        "status": "ok",
        "is_pro": True,
        "sku": sku,
        "expires_at": expires_iso,
        "active_entitlements": entitlements,
        "message": "Neş'eli Pro paketin başarıyla aktifleştirildi! 🎉",
    }


@app.post("/billing/redeem-code")
def redeem_pro_access_code(payload: RedeemProCodeRequest, user: dict = Depends(require_user)):
    code = payload.code.strip().upper()
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM promo_codes WHERE code = ? AND is_active = 1",
            (code,),
        ).fetchone()
        if not row or int(row["used_count"]) >= int(row["max_uses"]):
            raise HTTPException(status_code=404, detail="Erişim kodu geçersiz veya kullanım hakkı dolmuş.")

        sku = row["sku"]
        days = int(row["days"] or 30)
        expires_iso = (now + timedelta(days=days)).isoformat()
        purchase_token = f"promo:{code}:u{user['id']}"

        existing = conn.execute(
            "SELECT id FROM user_entitlements WHERE purchase_token = ?",
            (purchase_token,),
        ).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="Bu erişim kodu hesabında zaten kullanılmış.")

        conn.execute(
            "UPDATE promo_codes SET used_count = used_count + 1 WHERE code = ?",
            (code,),
        )
        conn.execute(
            """
            INSERT INTO user_entitlements
                (user_id, sku, provider, purchase_token, status, expires_at, created_at, updated_at)
            VALUES (?, ?, 'promo_code', ?, 'active', ?, ?, ?)
            """,
            (user["id"], sku, purchase_token, expires_iso, now_iso, now_iso),
        )
        conn.commit()

    entitlements = _get_user_active_entitlements(user["id"])
    return {
        "status": "ok",
        "is_pro": True,
        "sku": sku,
        "expires_at": expires_iso,
        "active_entitlements": entitlements,
        "message": "Neş'eli Pro erişim kodun aktifleştirildi! 🎉",
    }


@app.post("/billing/admin/create-code", dependencies=[Depends(require_admin_key)])
def admin_create_pro_code(payload: AdminCreateProCodeRequest):
    sku = payload.sku.strip()
    if sku not in PRO_PLAN_BY_SKU:
        raise HTTPException(status_code=400, detail="Geçersiz paket SKU.")
    code = (payload.code or f"NES-{secrets.token_hex(3).upper()}").strip().upper()
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO promo_codes (code, sku, days, max_uses, used_count, is_active, created_at)
            VALUES (?, ?, ?, ?, 0, 1, ?)
            """,
            (code, sku, payload.days, payload.max_uses, now_iso),
        )
        conn.commit()
    return {
        "status": "ok",
        "code": code,
        "sku": sku,
        "days": payload.days,
        "max_uses": payload.max_uses,
    }


# === Kurumsal (B2B) Okul, Kurs ve Şirket İK Altyapısı ===
class CorporateInquiryRequest(BaseModel):
    org_name: str = Field(..., min_length=2, max_length=140)
    segment: str = Field(default="okul", max_length=40)
    contact_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=4, max_length=160)
    phone: str = Field(..., min_length=7, max_length=40)
    student_count: int = Field(default=50, ge=1, le=50000)
    package_interest: Optional[str] = Field(default="", max_length=80)
    notes: Optional[str] = Field(default="", max_length=800)


class AdminCreateOrgRequest(BaseModel):
    code: Optional[str] = Field(default=None, max_length=40)
    name: str = Field(..., min_length=2, max_length=140)
    segment: str = Field(default="okul", max_length=40)
    pdf_brand_title: Optional[str] = Field(default=None, max_length=140)
    contact_name: Optional[str] = Field(default="", max_length=120)
    contact_email: Optional[str] = Field(default="", max_length=160)
    contact_phone: Optional[str] = Field(default="", max_length=40)
    student_limit: int = Field(default=100, ge=1, le=50000)
    days: int = Field(default=365, ge=1, le=3650)


@app.get("/corporate/org/{code}")
def get_corporate_organization_info(code: str):
    org = _get_active_organization(code)
    if not org:
        raise HTTPException(status_code=404, detail="Kurumsal kod geçersiz veya süresi dolmuş.")
    return {
        "active": True,
        "code": org["code"],
        "name": org["name"],
        "pdf_brand_title": org.get("pdf_brand_title") or org["name"],
        "segment": org.get("segment") or "okul",
        "expires_at": org.get("expires_at"),
    }


@app.get("/corporate/sample-pdf")
def get_corporate_sample_pdf(
    org_name: str = Query(default="Örnek Kurum Koleji", min_length=2, max_length=120),
    download: bool = Query(default=False),
    lang: str = Query(default="tr"),
):
    brand = org_name.strip()[:120]
    safe_lang = (lang or "tr").strip().lower()
    if safe_lang not in SUPPORTED_LANGS:
        safe_lang = "tr"
    pdf_lang = "en" if safe_lang == "zh" else safe_lang

    sample_answers = [
        {"difficulty": "kolay", "question": "3x - 7 = 14 denkleminde x değeri kaçtır?", "chosen_letter": "C", "chosen_text": "7", "correct_letter": "C", "correct_answer": "7", "status": "correct"},
        {"difficulty": "orta", "question": "Bir okul kütüphanesindeki 180 kitabın 2/5'i ödünç verildiğinde kütüphanede kaç kitap kalır?", "chosen_letter": "B", "chosen_text": "108", "correct_letter": "B", "correct_answer": "108", "status": "correct"},
        {"difficulty": "kolay", "question": "Çevresi 48 cm olan bir karenin alanı kaç santimetrekaredir?", "chosen_letter": "A", "chosen_text": "144", "correct_letter": "A", "correct_answer": "144", "status": "correct"},
        {"difficulty": "orta", "question": "Bir mağazada 400 TL'lik ürüne %25 indirim yapılırsa yeni satış fiyatı kaç TL olur?", "chosen_letter": "D", "chosen_text": "300", "correct_letter": "D", "correct_answer": "300", "status": "correct"},
        {"difficulty": "zor", "question": "Kenar uzunlukları 12 cm ve 18 cm olan dikdörtgen eş karelere bölünürse en az kaç kare elde edilir?", "chosen_letter": "A", "chosen_text": "4", "correct_letter": "D", "correct_answer": "6", "status": "wrong"},
    ]
    level_label = "8. Sınıf (LGS)"
    group_name = "Zirve Grubu"
    if pdf_lang != "tr":
        q_texts = [a["question"] for a in sample_answers] + [level_label, group_name]
        q_tmap = translate_batch(q_texts, pdf_lang)
        for a in sample_answers:
            a["question_tr"] = a["question"]
            a["question"] = q_tmap.get(a["question"], a["question"])
        level_label = q_tmap.get(level_label, level_label)
        group_name = q_tmap.get(group_name, group_name)

    sample_report = {
        "student_name": "Elif Yılmaz",
        "org_name": brand,
        "lang": pdf_lang,
        "level": "ortaokul_8",
        "level_label": level_label,
        "group_name": group_name,
        "support": "Kurumsal Takip",
        "correct_count": 16,
        "wrong_count": 3,
        "blank_count": 1,
        "total_questions": 20,
        "net_score": 15.0,
        "score_pct": 75,
        "penalty_divisor": 3,
        "duration_sec": 840,
        "difficulty_stats": {
            "kolay": {"total": 10, "correct": 9},
            "orta": {"total": 6, "correct": 5},
            "zor": {"total": 4, "correct": 2},
        },
        "advice": [
            f"{brand} öğrencisi genel olarak Zirve Grubu seviyesinde; temel ve orta düzey sorularda yüksek doğruluk sağlıyor.",
            "Zor / yeni nesil problemlerde başarı %50 (2/4). Haftalık 20 yeni nesil soru rutini ile %85+ hedeflenebilir.",
            "3 yanlış 1 doğruyu götürdüğü için 3 yanlış toplam 1 net kaybına yol açtı.",
        ],
        "answers": sample_answers,
    }
    pdf_bytes = generate_exam_result_pdf(sample_report, include_contact=False, translate_fn=translate_batch)
    filename = build_safe_pdf_filename(brand, "kurumsal-ornek")
    disp = "attachment" if download else "inline"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disp}; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Robots-Tag": "noindex, nofollow",
        },
    )


@app.post("/corporate/inquiry")
def submit_corporate_inquiry(payload: CorporateInquiryRequest, request: Request):
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    expires_iso = (now + timedelta(days=14)).isoformat()
    pilot_code = f"PILOT-{secrets.token_hex(3).upper()}"
    portal_key = f"YETKI-{secrets.token_hex(5).upper()}"
    org_name = payload.org_name.strip()
    segment = (payload.segment or "okul").strip().lower()[:40]

    try:
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO organizations (
                    code, name, segment, contact_name, contact_email, contact_phone,
                    pdf_brand_title, student_limit, expires_at, is_active, portal_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 30, ?, 1, ?, ?)
                """,
                (
                    pilot_code,
                    org_name,
                    segment,
                    payload.contact_name.strip(),
                    payload.email.strip(),
                    payload.phone.strip(),
                    org_name,
                    expires_iso,
                    portal_key,
                    now_iso,
                ),
            )
            cursor = conn.execute(
                """
                INSERT INTO corporate_inquiries (
                    org_name, segment, contact_name, email, phone, student_count,
                    package_interest, notes, demo_code, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    org_name,
                    segment,
                    payload.contact_name.strip(),
                    payload.email.strip(),
                    payload.phone.strip(),
                    payload.student_count,
                    (payload.package_interest or "").strip(),
                    (payload.notes or "").strip(),
                    pilot_code,
                    now_iso,
                ),
            )
            conn.commit()
            inq_id = cursor.lastrowid
    except Exception:
        raise HTTPException(status_code=500, detail="Kurumsal talep kaydedilemedi.")

    origin = _request_origin(request) or get_backend_url()
    pilot_test_url = f"{origin}/index.html?kurum={urllib.parse.quote(pilot_code)}"
    sample_pdf_url = f"{origin}/corporate/sample-pdf?org_name={urllib.parse.quote(org_name)}&download=1"

    wa_number = os.getenv("EXPERT_WHATSAPP_NUMBER", "905057074171").strip() or "905057074171"
    wa_text = (
        f"🏢 KURUMSAL PİLOT & TEKLİF TALEBİ\n"
        f"Kurum: {org_name} ({segment})\n"
        f"Yetkili: {payload.contact_name.strip()}\n"
        f"E-posta: {payload.email.strip()} | Tel: {payload.phone.strip()}\n"
        f"Öğrenci/Çalışan Sayısı: {payload.student_count}\n"
        f"Paket İlgisi: {payload.package_interest or '-'}\n"
        f"14 Günlük Pilot Kodu: {pilot_code}\n"
        f"Not: {payload.notes or '-'}"
    )
    wa_url = f"https://wa.me/{wa_number}?text={urllib.parse.quote(wa_text)}"

    if is_smtp_configured():
        expert_to = (
            os.getenv("EXPERT_EMAIL", "").strip()
            or os.getenv("SMTP_FROM", "").strip()
            or os.getenv("SMTP_USER", "").strip()
        )
        if expert_to:
            send_email_notification(
                expert_to,
                f"Neş'eli Matematik • Kurumsal Pilot Talebi ({org_name})",
                wa_text + f"\n\nPilot Test Linki: {pilot_test_url}\n",
            )

    return {
        "status": "ok",
        "id": inq_id,
        "org_name": org_name,
        "pilot_code": pilot_code,
        "portal_key": portal_key,
        "pilot_expires_at": expires_iso,
        "pilot_test_url": pilot_test_url,
        "sample_pdf_url": sample_pdf_url,
        "whatsapp_url": wa_url,
        "message": "14 günlük ücretsiz kurumsal pilot kodunuz ve yetkili panel anahtarınız oluşturuldu!",
    }


def _require_org_portal_access(
    x_org_code: Optional[str] = Header(default=None),
    x_org_portal_key: Optional[str] = Header(default=None),
) -> dict:
    clean_code = (x_org_code or "").strip().upper()
    clean_key = (x_org_portal_key or "").strip()
    if not clean_code or not clean_key:
        raise HTTPException(status_code=401, detail="Kurum kodu ve yetkili panel anahtarı gereklidir.")
    org = _get_active_organization(clean_code)
    if not org:
        raise HTTPException(status_code=404, detail="Kurum bulunamadı veya lisansı sona ermiş.")
    expected_key = (org.get("portal_key") or "").strip()
    if not expected_key or not hmac.compare_digest(clean_key, expected_key):
        raise HTTPException(status_code=403, detail="Kurum yetkili anahtarı geçersiz.")
    return org


@app.get("/corporate/portal/overview")
def corporate_portal_overview(org: dict = Depends(_require_org_portal_access)):
    org_code = org["code"]
    with get_db_connection() as conn:
        result_rows = conn.execute(
            """
            SELECT id, student_name, email, phone, level, level_label, group_name,
                   score_pct, net_score, correct_count, wrong_count, blank_count, pdf_url, created_at
            FROM org_exam_results
            WHERE org_code = ?
            ORDER BY id DESC
            LIMIT 500
            """,
            (org_code,),
        ).fetchall()
        cohort_rows = conn.execute(
            """
            SELECT * FROM level_cohorts
            WHERE org_code = ?
            ORDER BY level, group_key, cohort_number
            """,
            (org_code,),
        ).fetchall()
        cohorts_out: List[Dict[str, Any]] = []
        for c in cohort_rows:
            c_dict = _format_cohort_row(c)
            members = conn.execute(
                """
                SELECT student_name, email, phone, score_pct, net_score, joined_at
                FROM cohort_members
                WHERE cohort_id = ?
                ORDER BY id ASC
                """,
                (c_dict["cohort_id"],),
            ).fetchall()
            c_dict["members"] = [dict(m) for m in members]
            cohorts_out.append(c_dict)

        req_rows = conn.execute(
            """
            SELECT id, cohort_label, level, level_label, group_key, group_name,
                   package_format, group_size, total_hours, weekly_hours, duration_weeks,
                   student_name, email, phone, score_pct, net_score, notes, status, created_at
            FROM lesson_package_requests
            WHERE org_code = ?
            ORDER BY id DESC
            LIMIT 300
            """,
            (org_code,),
        ).fetchall()

    results = [dict(r) for r in result_rows]
    lesson_requests = [dict(r) for r in req_rows]
    avg_score = round(sum(int(i["score_pct"] or 0) for i in results) / len(results), 1) if results else 0.0
    return {
        "organization": {
            "code": org["code"],
            "name": org["name"],
            "segment": org.get("segment") or "okul",
            "contact_name": org.get("contact_name") or "",
            "contact_email": org.get("contact_email") or "",
            "contact_phone": org.get("contact_phone") or "",
            "student_limit": int(org.get("student_limit") or 100),
            "expires_at": org.get("expires_at"),
        },
        "stats": {
            "total_results": len(results),
            "average_score_pct": avg_score,
            "total_cohorts": len(cohorts_out),
            "total_lesson_requests": len(lesson_requests),
        },
        "cohorts": cohorts_out,
        "results": results,
        "lesson_requests": lesson_requests,
    }


@app.get("/corporate/portal/export.csv")
def corporate_portal_export_csv(org: dict = Depends(_require_org_portal_access)):
    import csv
    import io

    org_code = org["code"]
    with get_db_connection() as conn:
        result_rows = conn.execute(
            """
            SELECT student_name, email, phone, level_label, level, group_name,
                   score_pct, net_score, correct_count, wrong_count, blank_count, pdf_url, created_at
            FROM org_exam_results
            WHERE org_code = ?
            ORDER BY id DESC
            LIMIT 1000
            """,
            (org_code,),
        ).fetchall()
        req_rows = conn.execute(
            """
            SELECT student_name, email, phone, level_label, group_name, cohort_label,
                   package_format, group_size, total_hours, duration_weeks, score_pct, net_score, created_at
            FROM lesson_package_requests
            WHERE org_code = ?
            ORDER BY id DESC
            LIMIT 1000
            """,
            (org_code,),
        ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["--- KURUM ÖĞRENCİ SINAV SONUÇLARI ---", org["name"], org_code])
    writer.writerow(["Öğrenci", "E-posta", "Telefon", "Seviye", "Grup", "Başarı (%)", "Net", "Doğru", "Yanlış", "Boş", "PDF Rapor", "Tarih"])
    for it in result_rows:
        writer.writerow([
            it["student_name"], it["email"] or "", it["phone"] or "",
            it["level_label"] or it["level"], it["group_name"],
            it["score_pct"], it["net_score"], it["correct_count"],
            it["wrong_count"], it["blank_count"], it["pdf_url"], it["created_at"],
        ])
    writer.writerow([])
    writer.writerow(["--- KURUM ÖZEL DERS & GRUP TALEPLERİ ---", org["name"], org_code])
    writer.writerow(["Öğrenci", "E-posta", "Telefon", "Seviye", "Grup", "12'li Sınıf", "Format", "Kişi", "Saat", "Hafta", "Başarı (%)", "Net", "Tarih"])
    for rq in req_rows:
        writer.writerow([
            rq["student_name"], rq["email"], rq["phone"], rq["level_label"],
            rq["group_name"], rq["cohort_label"], rq["package_format"],
            rq["group_size"], rq["total_hours"], rq["duration_weeks"],
            rq["score_pct"], rq["net_score"], rq["created_at"],
        ])

    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="kurum-{org_code}-rapor.csv"'},
    )


@app.post("/corporate/admin/create-org", dependencies=[Depends(require_admin_key)])
def admin_create_organization(payload: AdminCreateOrgRequest):
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    expires_iso = (now + timedelta(days=payload.days)).isoformat()
    code = (payload.code or f"KURUM-{secrets.token_hex(3).upper()}").strip().upper()
    portal_key = f"YETKI-{secrets.token_hex(5).upper()}"
    brand = (payload.pdf_brand_title or payload.name).strip()
    with get_db_connection() as conn:
        existing_org = conn.execute("SELECT portal_key FROM organizations WHERE code = ?", (code,)).fetchone()
        if existing_org and (existing_org["portal_key"] or "").strip():
            portal_key = existing_org["portal_key"].strip()
        conn.execute(
            """
            INSERT OR REPLACE INTO organizations (
                code, name, segment, contact_name, contact_email, contact_phone,
                pdf_brand_title, student_limit, expires_at, is_active, portal_key, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                code,
                payload.name.strip(),
                payload.segment.strip().lower(),
                (payload.contact_name or "").strip(),
                (payload.contact_email or "").strip(),
                (payload.contact_phone or "").strip(),
                brand,
                payload.student_limit,
                expires_iso,
                portal_key,
                now_iso,
            ),
        )
        conn.commit()
    return {
        "status": "ok",
        "code": code,
        "portal_key": portal_key,
        "name": payload.name.strip(),
        "pdf_brand_title": brand,
        "student_limit": payload.student_limit,
        "expires_at": expires_iso,
    }


@app.get("/corporate/admin/inquiries", dependencies=[Depends(require_admin_key)])
def admin_list_corporate_inquiries():
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, org_name, segment, contact_name, student_count,
                   package_interest, notes, demo_code, created_at
            FROM corporate_inquiries
            ORDER BY id DESC
            LIMIT 100
            """
        ).fetchall()
    return {"count": len(rows), "inquiries": [dict(r) for r in rows]}


@app.get("/corporate/admin/org/{code}/results", dependencies=[Depends(require_admin_key)])
def admin_get_org_results(code: str, format: str = Query(default="json")):
    clean = code.strip().upper()
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT student_name, level, level_label, group_name, score_pct, net_score,
                   correct_count, wrong_count, blank_count, pdf_url, created_at
            FROM org_exam_results
            WHERE org_code = ?
            ORDER BY id DESC
            LIMIT 500
            """,
            (clean,),
        ).fetchall()
    items = [dict(r) for r in rows]

    if format.strip().lower() == "csv":
        import csv
        import io
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Öğrenci", "Seviye", "Grup", "Başarı (%)", "Net", "Doğru", "Yanlış", "Boş", "PDF Rapor", "Tarih"])
        for it in items:
            writer.writerow([
                it["student_name"], it["level_label"] or it["level"], it["group_name"],
                it["score_pct"], it["net_score"], it["correct_count"], it["wrong_count"],
                it["blank_count"], it["pdf_url"], it["created_at"],
            ])
        csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="kurum-{clean}-sonuclar.csv"'},
        )

    avg_score = round(sum(int(i["score_pct"] or 0) for i in items) / len(items), 1) if items else 0.0
    return {"org_code": clean, "count": len(items), "average_score_pct": avg_score, "results": items}


# === 12'şerli Seviye Grupları & Özel Ders Paketleri ===
COHORT_CAPACITY = 12
LESSON_WEEKLY_HOURS = 4

LESSON_PACKAGE_FORMATS: List[Dict[str, Any]] = [
    {
        "id": "birebir",
        "group_size": 1,
        "title": "Birebir Özel Ders",
        "badge": "1 Kişilik • Maksimum İlgi",
        "description": "Tamamen öğrencinin hızına ve eksik konularına özel birebir canlı ders programı.",
        "recommended": False,
    },
    {
        "id": "uclu",
        "group_size": 3,
        "title": "3'lü Mini Grup",
        "badge": "3 Kişilik • Yakın Takip",
        "description": "Aynı seviyedeki 3 öğrenciyle etkileşimli, yüksek katılımlı mini grup eğitimi.",
        "recommended": False,
    },
    {
        "id": "altili",
        "group_size": 6,
        "title": "6'lı Odak Grubu",
        "badge": "6 Kişilik • Dengeli Tempo",
        "description": "Aynı düzeydeki 6 öğrenciyle sistemli konu anlatımı ve soru çözüm kampı.",
        "recommended": False,
    },
    {
        "id": "onikili",
        "group_size": 12,
        "title": "12'li Seviye Sınıfı",
        "badge": "12 Kişilik • Seviye Eşleşmeli",
        "description": "Sınav sonucu aynı seviyede olan 12 öğrenciyle düzenli ve ekonomik canlı sınıf.",
        "recommended": True,
    },
]

LESSON_PACKAGE_DURATIONS: List[Dict[str, Any]] = [
    {
        "hours": 20,
        "weekly_hours": LESSON_WEEKLY_HOURS,
        "weeks": 20 // LESSON_WEEKLY_HOURS,
        "label": "20 Saat • 5 Hafta",
        "tag": "Hızlı Toparlama",
        "recommended": False,
    },
    {
        "hours": 40,
        "weekly_hours": LESSON_WEEKLY_HOURS,
        "weeks": 40 // LESSON_WEEKLY_HOURS,
        "label": "40 Saat • 10 Hafta",
        "tag": "En Popüler",
        "recommended": True,
    },
    {
        "hours": 60,
        "weekly_hours": LESSON_WEEKLY_HOURS,
        "weeks": 60 // LESSON_WEEKLY_HOURS,
        "label": "60 Saat • 15 Hafta",
        "tag": "Kapsamlı Program",
        "recommended": False,
    },
]

LESSON_FORMAT_BY_ID: Dict[str, Dict[str, Any]] = {f["id"]: f for f in LESSON_PACKAGE_FORMATS}
LESSON_DURATION_BY_HOURS: Dict[int, Dict[str, Any]] = {d["hours"]: d for d in LESSON_PACKAGE_DURATIONS}

GROUP_KEY_DEFAULT_NAMES: Dict[str, str] = {
    "groupSirin": "Şirin Grubu",
    "groupNeseli": "Neş'eli Grubu",
    "groupTatli": "Tatlı Grubu",
    "groupZirve": "Zirve Grubu",
}


def _normalize_cohort_level(level: str) -> str:
    raw = (level or "").strip().lower()
    if raw.startswith("yazili_"):
        parts = raw.split("_")
        # yazili_2026_1_ortaokul_7 -> ortaokul_7
        for idx, p in enumerate(parts):
            if p in ("ilkokul", "ortaokul", "lise") and idx + 1 < len(parts):
                return f"{p}_{parts[idx + 1]}"
            if p in ("tyt", "ayt", "kpss", "dgs", "ales"):
                return p
    return raw or "genel"


def _resolve_group_key(group_key: Optional[str] = None, group_name: Optional[str] = None, score_pct: Optional[int] = None) -> tuple[str, str]:
    gk = (group_key or "").strip()
    if gk in GROUP_KEY_DEFAULT_NAMES:
        return gk, (group_name or "").strip() or GROUP_KEY_DEFAULT_NAMES[gk]
    low = (group_name or "").strip().lower()
    if "zirve" in low or "peak" in low or "gipfel" in low or "lûtke" in low or "القمة" in low or "巅峰" in low:
        return "groupZirve", (group_name or "").strip() or GROUP_KEY_DEFAULT_NAMES["groupZirve"]
    if "tatl" in low or "sweet" in low or "süß" in low or "şîrîn" in low or "الحلو" in low or "甜蜜" in low:
        return "groupTatli", (group_name or "").strip() or GROUP_KEY_DEFAULT_NAMES["groupTatli"]
    if "neş" in low or "nes" in low or "joyful" in low or "fröhlich" in low:
        return "groupNeseli", (group_name or "").strip() or GROUP_KEY_DEFAULT_NAMES["groupNeseli"]
    if "şirin" in low or "sirin" in low or "cute" in low or "niedlich" in low:
        return "groupSirin", (group_name or "").strip() or GROUP_KEY_DEFAULT_NAMES["groupSirin"]
    if score_pct is not None:
        sc = int(score_pct)
        if sc < 25:
            return "groupSirin", GROUP_KEY_DEFAULT_NAMES["groupSirin"]
        if sc < 50:
            return "groupNeseli", GROUP_KEY_DEFAULT_NAMES["groupNeseli"]
        if sc < 75:
            return "groupTatli", GROUP_KEY_DEFAULT_NAMES["groupTatli"]
        return "groupZirve", GROUP_KEY_DEFAULT_NAMES["groupZirve"]
    return "groupNeseli", GROUP_KEY_DEFAULT_NAMES["groupNeseli"]


def _format_cohort_row(row: sqlite3.Row) -> Dict[str, Any]:
    cap = int(row["capacity"] or COHORT_CAPACITY)
    cnt = int(row["member_count"] or 0)
    num = int(row["cohort_number"] or 1)
    org_c = str(row["org_code"] or "") if "org_code" in row.keys() else ""
    return {
        "cohort_id": int(row["id"]),
        "org_code": org_c,
        "level": row["level"],
        "group_key": row["group_key"],
        "group_name": row["group_name"],
        "cohort_number": num,
        "cohort_label": f"{num}. Grup ({cnt}/{cap})",
        "capacity": cap,
        "member_count": cnt,
        "remaining_spots": max(0, cap - cnt),
        "status": row["status"],
    }


def _get_or_create_open_cohort(
    conn: sqlite3.Connection,
    level: str,
    group_key: str,
    group_name: str,
    org_code: str = "",
) -> sqlite3.Row:
    clean_org = (org_code or "").strip().upper()
    row = conn.execute(
        """
        SELECT * FROM level_cohorts
        WHERE org_code = ? AND level = ? AND group_key = ? AND member_count < capacity
        ORDER BY cohort_number ASC
        LIMIT 1
        """,
        (clean_org, level, group_key),
    ).fetchone()
    if row:
        return row
    last = conn.execute(
        "SELECT COALESCE(MAX(cohort_number), 0) AS max_num FROM level_cohorts WHERE org_code = ? AND level = ? AND group_key = ?",
        (clean_org, level, group_key),
    ).fetchone()
    next_num = int(last["max_num"] or 0) + 1
    now_iso = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO level_cohorts (org_code, level, group_key, group_name, cohort_number, capacity, member_count, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, 'open', ?)
        """,
        (clean_org, level, group_key, group_name, next_num, COHORT_CAPACITY, now_iso),
    )
    return conn.execute(
        "SELECT * FROM level_cohorts WHERE org_code = ? AND level = ? AND group_key = ? AND cohort_number = ?",
        (clean_org, level, group_key, next_num),
    ).fetchone()


def _assign_student_to_level_cohort(
    level: str,
    group_key: Optional[str],
    group_name: Optional[str],
    member_key: str,
    student_name: str = "",
    email: str = "",
    phone: str = "",
    score_pct: int = 0,
    net_score: float = 0.0,
    org_code: str = "",
) -> Dict[str, Any]:
    norm_level = _normalize_cohort_level(level)
    gk, gname = _resolve_group_key(group_key, group_name, score_pct)
    clean_org = (org_code or "").strip().upper()
    clean_key = (member_key or "").strip().lower() or f"anon:{secrets.token_hex(6)}"
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_db_connection() as conn:
        existing_membership = conn.execute(
            """
            SELECT lc.* FROM cohort_members cm
            JOIN level_cohorts lc ON lc.id = cm.cohort_id
            WHERE cm.member_key = ? AND lc.org_code = ? AND lc.level = ? AND lc.group_key = ?
            LIMIT 1
            """,
            (clean_key, clean_org, norm_level, gk),
        ).fetchone()
        if existing_membership:
            conn.execute(
                """
                UPDATE cohort_members
                SET student_name = COALESCE(NULLIF(?, ''), student_name),
                    email = COALESCE(NULLIF(?, ''), email),
                    phone = COALESCE(NULLIF(?, ''), phone),
                    score_pct = ?,
                    net_score = ?
                WHERE cohort_id = ? AND member_key = ?
                """,
                (student_name.strip(), email.strip().lower(), phone.strip(), int(score_pct), round(float(net_score), 2), int(existing_membership["id"]), clean_key),
            )
            conn.commit()
            return _format_cohort_row(existing_membership)

        cohort = _get_or_create_open_cohort(conn, norm_level, gk, gname, org_code=clean_org)
        cohort_id = int(cohort["id"])
        conn.execute(
            """
            INSERT OR IGNORE INTO cohort_members
                (cohort_id, member_key, student_name, email, phone, score_pct, net_score, joined_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (cohort_id, clean_key, student_name.strip(), email.strip().lower(), phone.strip(), int(score_pct), round(float(net_score), 2), now_iso),
        )
        new_cnt = int(
            conn.execute("SELECT COUNT(*) FROM cohort_members WHERE cohort_id = ?", (cohort_id,)).fetchone()[0]
        )
        new_status = "full" if new_cnt >= int(cohort["capacity"] or COHORT_CAPACITY) else "open"
        conn.execute(
            "UPDATE level_cohorts SET member_count = ?, status = ? WHERE id = ?",
            (new_cnt, new_status, cohort_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM level_cohorts WHERE id = ?", (cohort_id,)).fetchone()
        return _format_cohort_row(updated)


def _get_cohort_snapshot(
    level: str,
    group_key: Optional[str] = None,
    group_name: Optional[str] = None,
    score_pct: Optional[int] = None,
    org_code: str = "",
) -> Dict[str, Any]:
    norm_level = _normalize_cohort_level(level)
    gk, gname = _resolve_group_key(group_key, group_name, score_pct)
    clean_org = (org_code or "").strip().upper()
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT * FROM level_cohorts
            WHERE org_code = ? AND level = ? AND group_key = ? AND member_count < capacity
            ORDER BY cohort_number ASC
            LIMIT 1
            """,
            (clean_org, norm_level, gk),
        ).fetchone()
        total_cohorts = int(
            conn.execute(
                "SELECT COUNT(*) FROM level_cohorts WHERE org_code = ? AND level = ? AND group_key = ?",
                (clean_org, norm_level, gk),
            ).fetchone()[0]
        )
        total_students = int(
            conn.execute(
                "SELECT COALESCE(SUM(member_count), 0) FROM level_cohorts WHERE org_code = ? AND level = ? AND group_key = ?",
                (clean_org, norm_level, gk),
            ).fetchone()[0]
        )
        if row:
            info = _format_cohort_row(row)
        else:
            next_num = total_cohorts + 1
            info = {
                "cohort_id": 0,
                "org_code": clean_org,
                "level": norm_level,
                "group_key": gk,
                "group_name": gname,
                "cohort_number": next_num,
                "cohort_label": f"{next_num}. Grup (0/{COHORT_CAPACITY})",
                "capacity": COHORT_CAPACITY,
                "member_count": 0,
                "remaining_spots": COHORT_CAPACITY,
                "status": "open",
            }
        info["total_cohorts_in_level"] = max(1, total_cohorts)
        info["total_students_in_level"] = total_students
        return info


class LessonPackageRequestPayload(BaseModel):
    level: str = Field(..., min_length=1, max_length=60)
    level_label: Optional[str] = Field(default="", max_length=100)
    group_key: Optional[str] = Field(default="", max_length=40)
    group_name: Optional[str] = Field(default="", max_length=80)
    package_format: str = Field(..., min_length=2, max_length=20)
    total_hours: int = Field(..., ge=20, le=60)
    student_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=160)
    phone: str = Field(..., min_length=7, max_length=40)
    score_pct: int = Field(default=0, ge=0, le=100)
    net_score: float = Field(default=0.0, ge=-200, le=500)
    notes: Optional[str] = Field(default="", max_length=500)
    org_code: Optional[str] = Field(default=None, max_length=40)
    lang: Optional[str] = Field(default="tr", max_length=10)


@app.get("/lessons/packages")
def get_lesson_packages(
    level: str = Query(default="ortaokul_8"),
    group_key: str = Query(default="groupNeseli"),
    group_name: str = Query(default=""),
    org_code: Optional[str] = Query(default=None),
    lang: str = Query(default="tr"),
    x_org_code: Optional[str] = Header(default=None),
):
    target_lang = (lang or "tr").strip().lower()
    if target_lang not in SUPPORTED_LANGS:
        target_lang = "tr"
    active_org = _get_active_organization(org_code or x_org_code)
    scoped_org_code = active_org["code"] if active_org else ""
    cohort = _get_cohort_snapshot(level, group_key, group_name, org_code=scoped_org_code)
    formats = [dict(f) for f in LESSON_PACKAGE_FORMATS]
    durations = [dict(d) for d in LESSON_PACKAGE_DURATIONS]
    intro_tr = (
        f"{active_org['name']} bünyesinde sınav sonucunda aynı düzeyde yer alan öğrenciler kendi içinde en fazla 12 kişilik seviye grupları hâlinde eşleştirilir. "
        "Bilgilerin ve ders talebin yalnızca kurum yetkilisiyle paylaşılır. "
        "Tüm paketler haftada 4 saat canlı ders düzeniyle 20 saat (5 hafta), 40 saat (10 hafta) ve 60 saat (15 hafta) seçenekleriyle sunulur."
        if active_org
        else "Sınav sonucunda aynı düzeyde yer alan öğrenciler en fazla 12 kişilik seviye grupları hâlinde eşleştirilir. "
        "İhtiyacına göre Birebir, 3'lü, 6'lı veya 12'li özel ders paketlerinden birini seçebilirsin. "
        "Tüm paketler haftada 4 saat canlı ders düzeniyle 20 saat (5 hafta), 40 saat (10 hafta) ve 60 saat (15 hafta) seçenekleriyle sunulur."
    )
    if target_lang != "tr":
        pool = [intro_tr]
        for f in formats:
            pool.extend([f["title"], f["badge"], f["description"]])
        for d in durations:
            pool.extend([d["label"], d["tag"]])
        tmap = translate_batch(pool, target_lang) or {}
        intro_tr = tmap.get(intro_tr, intro_tr)
        for f in formats:
            f["title"] = tmap.get(f["title"], f["title"])
            f["badge"] = tmap.get(f["badge"], f["badge"])
            f["description"] = tmap.get(f["description"], f["description"])
        for d in durations:
            d["label"] = tmap.get(d["label"], d["label"])
            d["tag"] = tmap.get(d["tag"], d["tag"])

    return {
        "cohort_capacity": COHORT_CAPACITY,
        "weekly_hours": LESSON_WEEKLY_HOURS,
        "is_corporate": bool(active_org),
        "org_code": scoped_org_code,
        "org_name": active_org["name"] if active_org else "",
        "org_contact_name": (active_org.get("contact_name") or "") if active_org else "",
        "intro": intro_tr,
        "cohort": cohort,
        "formats": formats,
        "durations": durations,
    }


@app.post("/lessons/request")
def create_lesson_package_request(
    payload: LessonPackageRequestPayload,
    user: Optional[dict] = Depends(get_optional_user),
    x_org_code: Optional[str] = Header(default=None),
):
    fmt_key = payload.package_format.strip().lower()
    if fmt_key not in LESSON_FORMAT_BY_ID:
        raise HTTPException(status_code=400, detail="Geçersiz ders paketi formatı (birebir, uclu, altili, onikili).")
    if payload.total_hours not in LESSON_DURATION_BY_HOURS:
        raise HTTPException(status_code=400, detail="Geçersiz ders saati seçimi (20, 40 veya 60 saat).")

    fmt = LESSON_FORMAT_BY_ID[fmt_key]
    dur = LESSON_DURATION_BY_HOURS[payload.total_hours]
    norm_level = _normalize_cohort_level(payload.level)
    gk, gname = _resolve_group_key(payload.group_key, payload.group_name, payload.score_pct)
    active_org = _get_active_organization(payload.org_code or x_org_code)
    scoped_org_code = active_org["code"] if active_org else ""
    member_key = f"user:{user['id']}" if user else f"email:{payload.email.strip().lower()}"

    cohort = _assign_student_to_level_cohort(
        level=norm_level,
        group_key=gk,
        group_name=gname,
        member_key=member_key,
        student_name=payload.student_name,
        email=payload.email,
        phone=payload.phone,
        score_pct=payload.score_pct,
        net_score=payload.net_score,
        org_code=scoped_org_code,
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO lesson_package_requests (
                org_code, cohort_id, cohort_label, level, level_label, group_key, group_name,
                package_format, group_size, total_hours, weekly_hours, duration_weeks,
                student_name, email, phone, score_pct, net_score, notes, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                scoped_org_code,
                cohort["cohort_id"],
                cohort["cohort_label"],
                norm_level,
                (payload.level_label or norm_level.upper()).strip(),
                gk,
                gname,
                fmt_key,
                fmt["group_size"],
                dur["hours"],
                dur["weekly_hours"],
                dur["weeks"],
                payload.student_name.strip(),
                payload.email.strip().lower(),
                payload.phone.strip(),
                int(payload.score_pct),
                round(float(payload.net_score), 2),
                (payload.notes or "").strip(),
                now_iso,
            ),
        )
        req_id = int(cur.lastrowid or 0)
        conn.commit()

    level_disp = (payload.level_label or norm_level.upper()).strip()
    net_str = f"{float(payload.net_score):.2f}".rstrip("0").rstrip(".")

    if active_org:
        # Kurumsal öğrenci talebi YALNIZCA kurumun kendi yetkilisine gider (B2C WhatsApp/e-posta kullanılmaz)
        wa_text = (
            f"🏢 {active_org['name']} — Öğrenci Ders Paketi Talebi\n"
            f"• Öğrenci: {payload.student_name.strip()} ({payload.phone.strip()})\n"
            f"• Kurum İçi Seviye & 12'li Sınıf: {level_disp} — {gname} ({cohort['cohort_label']})\n"
            f"• Sınav Sonucu: {net_str} Net (%{payload.score_pct})\n"
            f"• Seçilen Paket: {fmt['title']} ({fmt['group_size']} Kişilik)\n"
            f"• Ders Programı: {dur['hours']} Saat • {dur['weeks']} Hafta (Haftada {dur['weekly_hours']} Saat)"
        )
        wa_url = _build_org_whatsapp_url(active_org, wa_text)
        org_email = (active_org.get("contact_email") or "").strip()
        if is_smtp_configured() and org_email:
            send_email_notification(
                org_email,
                f"{active_org['name']} • Yeni Öğrenci Ders Talebi ({payload.student_name.strip()})",
                wa_text + f"\n• E-posta: {payload.email.strip().lower()}\n",
            )
        contact_disp = (active_org.get("contact_name") or active_org["name"]).strip()
        msg_text = (
            f"Ön kaydın yalnızca {active_org['name']} yetkilisine ({contact_disp}) güvenle iletildi! "
            f"Kurum içi {level_disp} • {gname} {cohort['cohort_label']} sınıfına yerleştirildin "
            f"({fmt['title']} • {dur['hours']} Saat / {dur['weeks']} Hafta)."
        )
    else:
        wa_text = (
            f"Merhaba Neş'eli Matematik! Seviye belirleme sınavımı tamamladım ve özel ders paketine ön kayıt oluşturmak istiyorum.\n"
            f"• Öğrenci: {payload.student_name.strip()}\n"
            f"• Seviye & Grup: {level_disp} — {gname} ({cohort['cohort_label']})\n"
            f"• Sınav Sonucu: {net_str} Net (%{payload.score_pct})\n"
            f"• Seçilen Paket: {fmt['title']} ({fmt['group_size']} Kişilik)\n"
            f"• Ders Programı: {dur['hours']} Saat • {dur['weeks']} Hafta (Haftada {dur['weekly_hours']} Saat)"
        )
        wa_url = f"https://wa.me/905057074171?text={urllib.parse.quote(wa_text)}"
        msg_text = (
            f"Ön kaydın alındı! {level_disp} • {gname} {cohort['cohort_label']} sınıfına yerleştirildin "
            f"({fmt['title']} • {dur['hours']} Saat / {dur['weeks']} Hafta)."
        )

    return {
        "status": "ok",
        "request_id": req_id,
        "is_corporate": bool(active_org),
        "org_code": scoped_org_code,
        "org_name": active_org["name"] if active_org else "",
        "cohort": cohort,
        "package": {
            "format_id": fmt_key,
            "title": fmt["title"],
            "group_size": fmt["group_size"],
            "total_hours": dur["hours"],
            "weekly_hours": dur["weekly_hours"],
            "duration_weeks": dur["weeks"],
        },
        "whatsapp_url": wa_url,
        "message": msg_text,
    }


@app.get("/lessons/admin/cohorts")
def admin_list_lesson_cohorts(
    level: Optional[str] = Query(default=None),
    org_code: Optional[str] = Query(default=""),
    _: None = Depends(require_admin_key),
):
    # Varsayılan org_code='' (yalnızca bireysel B2C); kurumsal kayıtlar ayrı tutulur
    clean_org = (org_code or "").strip().upper()
    with get_db_connection() as conn:
        if level:
            norm = _normalize_cohort_level(level)
            cohorts = conn.execute(
                "SELECT * FROM level_cohorts WHERE org_code = ? AND level = ? ORDER BY level, group_key, cohort_number",
                (clean_org, norm),
            ).fetchall()
        else:
            cohorts = conn.execute(
                "SELECT * FROM level_cohorts WHERE org_code = ? ORDER BY level, group_key, cohort_number",
                (clean_org,),
            ).fetchall()
        reqs = conn.execute(
            "SELECT * FROM lesson_package_requests WHERE org_code = ? ORDER BY id DESC LIMIT 100",
            (clean_org,),
        ).fetchall()
    return {
        "scope": clean_org or "B2C_BIREYSEL",
        "cohort_capacity": COHORT_CAPACITY,
        "weekly_hours": LESSON_WEEKLY_HOURS,
        "cohorts": [_format_cohort_row(c) for c in cohorts],
        "requests": [dict(r) for r in reqs],
    }


@app.get("/api/health")
def api_health():
    return {
        "message": "Neş'eli Matematik API çalışıyor 🚀",
        "endpoints": [
            "/api/health",
            "/.well-known/assetlinks.json",
            "/auth/providers",
            "/auth/register",
            "/auth/login",
            "/auth/logout",
            "/auth/me",
            "/exam-attempts/",
            "/exam-attempts/my",
            "/written-exams/status",
            "/written-exams/questions/{level}?lang={tr|en|ku|de|ar|zh}",
            "/written-exams/subscribe",
            "/written-exams/notify-all",
            "/notifications/my",
            "/notifications/read-all",
            "/notifications/push/vapid-public-key",
            "/notifications/push/status",
            "/notifications/push/subscribe",
            "/notifications/push/unsubscribe",
            "/notifications/push/test",
            "/notifications/push/send",
            "/billing/plans",
            "/billing/me",
            "/billing/google-play/verify",
            "/billing/redeem-code",
            "/billing/admin/create-code",
            "/corporate/org/{code}",
            "/corporate/sample-pdf",
            "/corporate/inquiry",
            "/corporate/portal/overview",
            "/corporate/portal/export.csv",
            "/corporate/admin/create-org",
            "/corporate/admin/inquiries",
            "/corporate/admin/org/{code}/results",
            "/lessons/packages",
            "/lessons/request",
            "/lessons/admin/cohorts",
            "/get-questions/{level}?lang={tr|en|ku|de|ar|zh}",
            "/translate-questions/",
            "/check-answer/",
            "/register/",
            "/reports/{token}.pdf",
            "/advisor/chat",
            "/advisor/leads",
        ],
        "persistence": get_sync_status(),
        "status": "OK",
    }


if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
else:
    @app.get("/")
    def root():
        return api_health()
