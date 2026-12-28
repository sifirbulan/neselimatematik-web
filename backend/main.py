from datetime import datetime, timezone
import json
import random
import sqlite3
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Neş'eli Matematik FastAPI Uygulaması
app = FastAPI(title="Neş'eli Matematik API", version="2.2")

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


def normalize_text(value: str) -> str:
    return (
        value.strip()
        .lower()
        .replace("\u2212", "-")   # Unicode eksi -> ASCII tire
        .replace("\u2019", "'")   # Kıvrık kesme -> düz kesme
        .replace("\u00d7", "x")   # Çarpma işareti -> x
        .replace(",", ".")        # Ondalık virgül toleransı
    )


def load_questions():
    try:
        with open(QUESTIONS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Soru dosyası okunamadı: {e}")


@app.get("/get-questions/{level}")
def get_questions(level: str):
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
    selected_questions.extend(random.sample(easy, min(len(easy), easy_count)))
    selected_questions.extend(random.sample(medium, min(len(medium), medium_count)))
    selected_questions.extend(random.sample(hard, min(len(hard), hard_count)))

    random.shuffle(selected_questions)
    return selected_questions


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
                    if req_a == normalize_text(correct_raw):
                        return {"correct": True, "result": "✅ Doğru cevap!"}
                    return {
                        "correct": False,
                        "correct_answer": correct_raw,
                        "result": f"❌ Yanlış. Doğru cevap: {correct_raw}",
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
        "endpoints": ["/get-questions/{level}", "/check-answer/", "/register/"],
        "status": "OK",
    }
