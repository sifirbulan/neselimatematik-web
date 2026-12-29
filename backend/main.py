from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import random
import re
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Neş'eli Matematik FastAPI Uygulaması
app = FastAPI(title="Neş'eli Matematik API", version="2.4")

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
def get_questions(level: str, lang: str = Query(default="tr")):
    data = load_questions()

    if level not in data:
        raise HTTPException(status_code=404, detail="Bu seviye için soru bulunamadı.")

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
            "/get-questions/{level}?lang={tr|en|ku|de|ar|zh}",
            "/translate-questions/",
            "/check-answer/",
            "/register/",
        ],
        "status": "OK",
    }
