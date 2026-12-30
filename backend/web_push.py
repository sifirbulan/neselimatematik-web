import base64
from datetime import datetime, timedelta, timezone
import json
import os
from typing import Any, Callable, Dict, Optional, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

try:
    from pywebpush import WebPushException, webpush
except ImportError:  # pragma: no cover
    WebPushException = Exception  # type: ignore
    webpush = None  # type: ignore

TR_TZ = timezone(timedelta(hours=3))
DEFAULT_VAPID_SUBJECT = "mailto:bilgi@neselimatematik.com"


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def generate_vapid_keypair() -> Tuple[str, str]:
    """RFC 8292 uyumlu P-256 VAPID (public_key, private_key) base64url anahtar çifti üretir."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    priv_num = private_key.private_numbers().private_value
    priv_raw = priv_num.to_bytes(32, byteorder="big")
    pub_raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    return _b64url_encode(pub_raw), _b64url_encode(priv_raw)


def is_within_tr_notification_window(now_utc: Optional[datetime] = None) -> bool:
    """KVKK ve proje kuralı gereği TR saatiyle 09:00-20:00 aralığını doğrular."""
    now = now_utc or datetime.now(timezone.utc)
    tr_now = now.astimezone(TR_TZ)
    return 9 <= tr_now.hour < 20


def resolve_vapid_keys(
    settings_loader: Optional[Callable[[str], Optional[str]]] = None,
    settings_saver: Optional[Callable[[str, str], None]] = None,
) -> Dict[str, str]:
    """Önce ortam değişkenlerinden, yoksa yerel DB ayarlarından VAPID anahtarlarını döndürür."""
    pub = os.getenv("VAPID_PUBLIC_KEY", "").strip()
    priv = os.getenv("VAPID_PRIVATE_KEY", "").strip()
    subject = os.getenv("VAPID_SUBJECT", "").strip() or DEFAULT_VAPID_SUBJECT

    if pub and priv:
        return {"public_key": pub, "private_key": priv, "subject": subject, "source": "env"}

    if settings_loader:
        db_pub = (settings_loader("vapid_public_key") or "").strip()
        db_priv = (settings_loader("vapid_private_key") or "").strip()
        if db_pub and db_priv:
            return {"public_key": db_pub, "private_key": db_priv, "subject": subject, "source": "db"}

    # İlk çalıştırmada yerel geliştirme / yedek amaçlı otomatik üret
    gen_pub, gen_priv = generate_vapid_keypair()
    if settings_saver:
        try:
            settings_saver("vapid_public_key", gen_pub)
            settings_saver("vapid_private_key", gen_priv)
        except Exception:
            pass
    return {"public_key": gen_pub, "private_key": gen_priv, "subject": subject, "source": "generated"}


def send_web_push_message(
    endpoint: str,
    p256dh: str,
    auth: str,
    title: str,
    body: str,
    url: str = "./index.html",
    tag: str = "neseli-notification",
    vapid_private_key: str = "",
    vapid_subject: str = DEFAULT_VAPID_SUBJECT,
) -> Tuple[bool, bool, str]:
    """
    Tek bir tarayıcı/cihaz aboneliğine şifreli Web Push ekran bildirimi gönderir.
    Dönüş: (sent_ok, subscription_expired, short_reason)
    """
    if webpush is None:
        return False, False, "pywebpush kurulu değil"
    if not (endpoint and p256dh and auth and vapid_private_key):
        return False, False, "eksik abonelik veya VAPID anahtarı"

    payload_dict: Dict[str, Any] = {
        "title": str(title or "Neş'eli Matematik")[:120],
        "body": str(body or "")[:320],
        "url": str(url or "./index.html")[:400],
        "tag": str(tag or "neseli-notification")[:64],
        "icon": "./icons/icon-192.png",
        "badge": "./icons/icon-192.png",
        "timestamp": int(datetime.now(timezone.utc).timestamp() * 1000),
    }

    subscription_info = {
        "endpoint": endpoint,
        "keys": {
            "p256dh": p256dh,
            "auth": auth,
        },
    }

    try:
        webpush(
            subscription_info=subscription_info,
            data=json.dumps(payload_dict, ensure_ascii=False),
            vapid_private_key=vapid_private_key,
            vapid_claims={"sub": vapid_subject or DEFAULT_VAPID_SUBJECT},
            ttl=86400,
            timeout=10,
        )
        return True, False, "sent"
    except WebPushException as exc:
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
        if status_code in (404, 410):
            return False, True, f"expired_{status_code}"
        return False, False, f"push_http_{status_code or 'error'}"
    except Exception:
        return False, False, "push_error"
