"""
Firestore Enterprise (REST API v1) destekli kalıcı SQLite senkronizasyon motoru.

Cloud Run Starter Tier (--max=1) geçici (/tmp) disk sınırını sıfır ek kütüphane ile aşar:
- Başlangıçta (cold-start) Firestore Enterprise veritabanındaki doğrulanmış SQLite anlık
  görüntüsünü atomik olarak geri yükler.
- Veritabanını değiştiren HTTP isteklerinden sonra güvenli çevrimiçi SQLite yedeği
  (conn.backup) alır, zlib ile sıkıştırır, SHA-256 ile bütünlük kontrolü yapar ve
  önce parçaları (sqlite_chunk_0..N), ardından meta belgeyi (sqlite_meta) yazar.
"""
from datetime import datetime, timezone
import base64
import hashlib
import json
import os
from pathlib import Path
try:
    import sqlite3
except ImportError:
    import pysqlite3 as sqlite3
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.request
import zlib

COLLECTION_NAME = "system_state"
META_DOC_ID = "sqlite_meta"
CHUNK_DOC_PREFIX = "sqlite_chunk_"
CHUNK_B64_LIMIT = 480_000  # Firestore 1 MiB belge sınırının güvenle altında
METADATA_TOKEN_URL = (
    "http://metadata.google.internal/computeMetadata/v1/"
    "instance/service-accounts/default/token"
)

_SYNC_LOCK = threading.Lock()
_TOKEN_CACHE: Dict[str, Any] = {"token": "", "expires_at": 0.0}
_STATE: Dict[str, Any] = {
    "enabled": False,
    "project_id": "",
    "database_id": "",
    "restored_on_boot": False,
    "last_sync_ok": None,
    "last_sync_at": None,
    "last_error": None,
    "last_sha256": "",
    "raw_bytes": 0,
    "compressed_bytes": 0,
    "chunk_count": 0,
}


def _load_firebase_applet_config() -> Dict[str, Any]:
    candidates = [
        Path(__file__).resolve().parent.parent / "firebase-applet-config.json",
        Path.cwd() / "firebase-applet-config.json",
    ]
    for path in candidates:
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {}


def _resolve_firestore_target() -> tuple[str, str]:
    cfg = _load_firebase_applet_config()
    project_id = (
        os.getenv("FIRESTORE_PROJECT_ID", "").strip()
        or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        or str(cfg.get("projectId") or "").strip()
    )
    database_id = (
        os.getenv("FIRESTORE_DATABASE_ID", "").strip()
        or str(cfg.get("firestoreDatabaseId") or "").strip()
    )
    return project_id, database_id


def is_firestore_sync_enabled() -> bool:
    flag = os.getenv("FIRESTORE_SYNC_ENABLED", "").strip().lower()
    if flag in {"0", "false", "no", "off"}:
        return False
    project_id, database_id = _resolve_firestore_target()
    if not project_id or not database_id:
        return False
    if flag in {"1", "true", "yes", "on"}:
        return True
    # Cloud Run üzerinde otomatik aktif (K_SERVICE ortam değişkeni Cloud Run tarafından atanır)
    return bool(os.getenv("K_SERVICE", "").strip())


def _get_access_token() -> Optional[str]:
    env_tok = os.getenv("GOOGLE_OAUTH_ACCESS_TOKEN", "").strip()
    if env_tok:
        return env_tok

    now = time.time()
    if _TOKEN_CACHE["token"] and now < float(_TOKEN_CACHE["expires_at"]) - 60:
        return str(_TOKEN_CACHE["token"])

    req = urllib.request.Request(
        METADATA_TOKEN_URL,
        headers={"Metadata-Flavor": "Google"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=4) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    tok = str(payload.get("access_token") or "").strip()
    expires_in = int(payload.get("expires_in", 300) or 300)
    if tok:
        _TOKEN_CACHE["token"] = tok
        _TOKEN_CACHE["expires_at"] = now + expires_in
        return tok
    return None


def _doc_url(project_id: str, database_id: str, doc_id: str) -> str:
    return (
        f"https://firestore.googleapis.com/v1/projects/{project_id}"
        f"/databases/{database_id}/documents/{COLLECTION_NAME}/{doc_id}"
    )


def _fs_get_doc(project_id: str, database_id: str, doc_id: str, token: str) -> Optional[Dict[str, Any]]:
    url = _doc_url(project_id, database_id, doc_id)
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "X-Goog-User-Project": project_id,
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def _fs_put_doc(project_id: str, database_id: str, doc_id: str, fields: Dict[str, Any], token: str) -> None:
    url = _doc_url(project_id, database_id, doc_id)
    body = json.dumps({"fields": fields}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Goog-User-Project": project_id,
        },
        method="PATCH",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def _take_consistent_sqlite_bytes(db_path: Path) -> bytes:
    if not db_path.exists():
        return b""
    fd, tmp_name = tempfile.mkstemp(prefix="nes_snap_", suffix=".db", dir=str(db_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        src = sqlite3.connect(str(db_path), timeout=10)
        dst = sqlite3.connect(str(tmp_path), timeout=10)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return tmp_path.read_bytes()
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def restore_sqlite_from_firestore(db_path: Path) -> bool:
    """Açılışta Firestore'daki en son doğrulanmış SQLite yedeğini yerel diske geri yükler."""
    project_id, database_id = _resolve_firestore_target()
    enabled = is_firestore_sync_enabled()
    _STATE["enabled"] = enabled
    _STATE["project_id"] = project_id
    _STATE["database_id"] = database_id
    if not enabled:
        return False

    with _SYNC_LOCK:
        try:
            token = _get_access_token()
            if not token:
                _STATE["last_error"] = "no_metadata_token"
                return False

            meta_doc = _fs_get_doc(project_id, database_id, META_DOC_ID, token)
            if not meta_doc:
                _STATE["restored_on_boot"] = False
                _STATE["last_error"] = None
                return False

            fields = meta_doc.get("fields") or {}
            expected_sha = str((fields.get("sha256") or {}).get("stringValue") or "")
            chunk_count = int((fields.get("chunk_count") or {}).get("integerValue") or 0)
            if not expected_sha or chunk_count <= 0 or chunk_count > 100:
                _STATE["last_error"] = "invalid_meta"
                return False

            b64_parts: List[str] = []
            for idx in range(chunk_count):
                c_doc = _fs_get_doc(project_id, database_id, f"{CHUNK_DOC_PREFIX}{idx}", token)
                if not c_doc:
                    _STATE["last_error"] = f"missing_chunk_{idx}"
                    return False
                c_fields = c_doc.get("fields") or {}
                c_sha = str((c_fields.get("sha256") or {}).get("stringValue") or "")
                if c_sha != expected_sha:
                    _STATE["last_error"] = f"chunk_sha_mismatch_{idx}"
                    return False
                b64_parts.append(str((c_fields.get("data") or {}).get("stringValue") or ""))

            compressed = base64.b64decode("".join(b64_parts).encode("ascii"))
            raw_bytes = zlib.decompress(compressed)
            actual_sha = hashlib.sha256(raw_bytes).hexdigest()
            if actual_sha != expected_sha:
                _STATE["last_error"] = "snapshot_sha_mismatch"
                return False

            db_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_restore = db_path.with_suffix(".restore.tmp")
            tmp_restore.write_bytes(raw_bytes)
            os.replace(tmp_restore, db_path)

            _STATE["restored_on_boot"] = True
            _STATE["last_sha256"] = actual_sha
            _STATE["raw_bytes"] = len(raw_bytes)
            _STATE["compressed_bytes"] = len(compressed)
            _STATE["chunk_count"] = chunk_count
            _STATE["last_sync_ok"] = True
            _STATE["last_sync_at"] = str((fields.get("updated_at") or {}).get("stringValue") or "")
            _STATE["last_error"] = None
            return True
        except Exception as exc:
            _STATE["last_error"] = f"restore_error:{type(exc).__name__}"
            return False


def sync_sqlite_to_firestore(db_path: Path, force: bool = False) -> bool:
    """SQLite veritabanı değiştiyse anlık görüntüyü sıkıştırıp Firestore'a atomik yazar."""
    if not is_firestore_sync_enabled():
        return False

    project_id, database_id = _resolve_firestore_target()
    with _SYNC_LOCK:
        try:
            raw_bytes = _take_consistent_sqlite_bytes(db_path)
            if not raw_bytes:
                return False
            sha256 = hashlib.sha256(raw_bytes).hexdigest()
            if not force and sha256 == _STATE.get("last_sha256"):
                return True

            token = _get_access_token()
            if not token:
                _STATE["last_sync_ok"] = False
                _STATE["last_error"] = "no_metadata_token"
                return False

            compressed = zlib.compress(raw_bytes, level=6)
            b64_str = base64.b64encode(compressed).decode("ascii")
            chunks = [
                b64_str[i : i + CHUNK_B64_LIMIT]
                for i in range(0, len(b64_str), CHUNK_B64_LIMIT)
            ] or [""]

            now_iso = datetime.now(timezone.utc).isoformat()
            # Önce tüm parçaları yaz; hepsi başarılı olunca meta belgeyi güncelle
            for idx, part in enumerate(chunks):
                _fs_put_doc(
                    project_id,
                    database_id,
                    f"{CHUNK_DOC_PREFIX}{idx}",
                    {
                        "index": {"integerValue": str(idx)},
                        "sha256": {"stringValue": sha256},
                        "data": {"stringValue": part},
                        "updated_at": {"stringValue": now_iso},
                    },
                    token,
                )

            _fs_put_doc(
                project_id,
                database_id,
                META_DOC_ID,
                {
                    "sha256": {"stringValue": sha256},
                    "raw_size": {"integerValue": str(len(raw_bytes))},
                    "compressed_size": {"integerValue": str(len(compressed))},
                    "chunk_count": {"integerValue": str(len(chunks))},
                    "updated_at": {"stringValue": now_iso},
                },
                token,
            )

            _STATE["last_sha256"] = sha256
            _STATE["raw_bytes"] = len(raw_bytes)
            _STATE["compressed_bytes"] = len(compressed)
            _STATE["chunk_count"] = len(chunks)
            _STATE["last_sync_ok"] = True
            _STATE["last_sync_at"] = now_iso
            _STATE["last_error"] = None
            return True
        except Exception as exc:
            _STATE["last_sync_ok"] = False
            _STATE["last_error"] = f"sync_error:{type(exc).__name__}"
            return False


def get_sync_status() -> Dict[str, Any]:
    return {
        "enabled": bool(_STATE.get("enabled")),
        "database_id": str(_STATE.get("database_id") or ""),
        "restored_on_boot": bool(_STATE.get("restored_on_boot")),
        "last_sync_ok": _STATE.get("last_sync_ok"),
        "last_sync_at": _STATE.get("last_sync_at"),
        "last_error": _STATE.get("last_error"),
        "raw_bytes": int(_STATE.get("raw_bytes") or 0),
        "compressed_bytes": int(_STATE.get("compressed_bytes") or 0),
        "chunk_count": int(_STATE.get("chunk_count") or 0),
    }
