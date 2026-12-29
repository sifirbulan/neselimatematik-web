from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Neş'eli Matematik FastAPI Uygulaması
app = FastAPI(title="Neş'eli Matematik API", version="2.5")

# CORS Ayarları (allow_origins=["*"] kullanıldığında allow_credentials=False olmalı)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).parent
QUESTIONS_PATH = BASE_DIR / "questions.json"
DB_PATH = BASE_DIR / "users.db"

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
    if low.startswith("ilkokul_"):
        return {"option_count": 3, "penalty_divisor": 0}
    if low.startswith("ortaokul_"):
        return {"option_count": 4, "penalty_divisor": 3}
    return {"option_count": 5, "penalty_divisor": 4}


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
        conn.commit()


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
    net_score: float = Field(..., ge=0)
    score_pct: int = Field(..., ge=0, le=100)
    group_name: str = Field(..., min_length=1, max_length=80)
    duration_sec: int = Field(default=0, ge=0)


class AnswerRequest(BaseModel):
    question: str
    answer: str


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=160)
    phone: str = Field(..., min_length=7, max_length=40)
    support: str = Field(..., min_length=1, max_length=40)
    level: str = Field(..., min_length=1, max_length=60)
    score: Optional[int] = Field(default=None, ge=0, le=100)
    group_name: Optional[str] = Field(default=None, max_length=80)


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


# === Kimlik Doğrulama Endpoint'leri ===
@app.get("/auth/providers")
def get_auth_providers():
    """Hangi sosyal medya OAuth sağlayıcılarının ortam değişkenleriyle yapılandırıldığını bildir."""
    return {
        "email": True,
        "google": bool(os.getenv("GOOGLE_CLIENT_ID")),
        "facebook": bool(os.getenv("FACEBOOK_APP_ID")),
        "apple": bool(os.getenv("APPLE_CLIENT_ID")),
    }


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


@app.post("/exam-attempts/")
def save_exam_attempt(data: ExamAttemptRequest, user: dict = Depends(require_user)):
    level = data.level.strip()
    existing = has_attempted_level(user["id"], level)
    if existing:
        raise HTTPException(
            status_code=409,
            detail="Bu sınava daha önce girdiniz. Her sınava yalnızca bir kez girilebilir.",
        )

    completed_at = datetime.now(timezone.utc).isoformat()
    try:
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO exam_attempts
                    (user_id, level, correct_count, wrong_count, blank_count,
                     net_score, score_pct, group_name, duration_sec, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user["id"],
                    level,
                    data.correct_count,
                    data.wrong_count,
                    data.blank_count,
                    round(data.net_score, 2),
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

    attempts = get_user_attempts(user["id"])
    return {
        "status": "ok",
        "attempts": attempts,
        "completed_levels": [a["level"] for a in attempts],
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


def needs_translation(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    if len(stripped) <= 3 and stripped.lower() not in {"var", "yok"}:
        return False
    return bool(WORD_RE.search(stripped))


def _fetch_translation_remote(text: str, target_lang: str) -> Optional[str]:
    gl = GOOGLE_LANG_MAP.get(target_lang)
    if gl:
        try:
            url = (
                "https://translate.googleapis.com/translate_a/single"
                f"?client=gtx&sl=tr&tl={gl}&dt=t&q={urllib.parse.quote(text)}"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                res = json.loads(r.read().decode("utf-8"))
                translated = "".join(part[0] for part in res[0] if part and part[0]).strip()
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
                translated = (res.get("responseData", {}) or {}).get("translatedText", "").strip()
                if translated:
                    return translated
        except Exception:
            pass

    return None


def translate_batch(texts: List[str], target_lang: str) -> Dict[str, str]:
    lang = (target_lang or "tr").strip().lower()
    unique_texts = list(dict.fromkeys(t for t in texts if t is not None))
    result = {t: t for t in unique_texts}

    if lang == "tr" or lang not in GOOGLE_LANG_MAP:
        return result

    candidates = [t for t in unique_texts if needs_translation(t)]
    if not candidates:
        return result

    missing: List[str] = []
    with get_db_connection() as conn:
        placeholders = ",".join("?" for _ in candidates)
        rows = conn.execute(
            f"""
            SELECT source_text, translated_text
            FROM translation_cache
            WHERE target_lang = ? AND source_text IN ({placeholders})
            """,
            [lang, *candidates],
        ).fetchall()
        cached_map = {row["source_text"]: row["translated_text"] for row in rows}

    for text in candidates:
        if text in cached_map:
            result[text] = cached_map[text]
        else:
            missing.append(text)

    if not missing:
        return result

    new_entries = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {text: pool.submit(_fetch_translation_remote, text, lang) for text in missing}
        for text, fut in futures.items():
            translated = fut.result()
            if translated:
                result[text] = translated
                new_entries.append((text, lang, translated))

    if new_entries:
        with get_db_connection() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO translation_cache (source_text, target_lang, translated_text)
                VALUES (?, ?, ?)
                """,
                new_entries,
            )
            conn.commit()

    return result


def translate_question_list(raw_questions: List[dict], lang: str, rules: Optional[Dict[str, int]] = None) -> List[dict]:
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
):
    data = load_questions()

    if level not in data:
        raise HTTPException(status_code=404, detail="Bu seviye için soru bulunamadı.")

    # Giriş yapmış öğrenci bu sınava daha önce girdiyse backend seviyesinde engelle
    if user:
        prev = has_attempted_level(user["id"], level)
        if prev:
            raise HTTPException(
                status_code=403,
                detail=f"Bu sınava daha önce girdiniz (Net: {prev['net_score']}, %{prev['score_pct']}). Her sınava yalnızca bir kez girilebilir.",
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
    return translate_question_list(selected_questions, lang, rules=rules)


@app.post("/translate-questions/")
def translate_questions(payload: TranslateQuestionsRequest):
    raw_items = [q.model_dump() for q in payload.questions]
    return translate_question_list(raw_items, payload.target_lang)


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


@app.post("/register/")
def register_student(data: RegisterRequest):
    created_at = datetime.now(timezone.utc).isoformat()
    try:
        with get_db_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO registrations (name, email, phone, support, level, score, group_name, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data.name.strip(),
                    data.email.strip(),
                    data.phone.strip(),
                    data.support.strip(),
                    data.level.strip(),
                    data.score,
                    data.group_name.strip() if data.group_name else None,
                    created_at,
                ),
            )
            conn.commit()
            reg_id = cursor.lastrowid
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Kayıt veritabanına yazılamadı: {e}")

    return {"status": "ok", "id": reg_id, "message": "Kayıt başarıyla oluşturuldu."}


@app.get("/")
def root():
    return {
        "message": "Neş'eli Matematik API çalışıyor 🚀",
        "endpoints": [
            "/auth/providers",
            "/auth/register",
            "/auth/login",
            "/auth/logout",
            "/auth/me",
            "/exam-attempts/",
            "/exam-attempts/my",
            "/get-questions/{level}?lang={tr|en|ku|de|ar|zh}",
            "/translate-questions/",
            "/check-answer/",
            "/register/",
        ],
        "status": "OK",
    }
