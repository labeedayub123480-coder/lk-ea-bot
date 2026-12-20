"""Firestore + encryption helpers used by the server.

Broker passwords are NEVER stored in plaintext. If you choose to cache a
password for auto-reconnect, it is encrypted with Fernet (ENCRYPTION_KEY).
By default we store only the MetaApi account id, so the password lives
only in memory during connect.
"""
import json
import firebase_admin
from firebase_admin import credentials, firestore
from cryptography.fernet import Fernet

from config import settings

_app = None
_db = None
_fernet = None


def init():
    global _app, _db, _fernet
    if _app is None:
        if settings.FIREBASE_CREDENTIALS:
            cred = credentials.Certificate(
                json.loads(settings.FIREBASE_CREDENTIALS))
        else:
            cred = credentials.ApplicationDefault()
        _app = firebase_admin.initialize_app(cred)
        _db = firestore.client()
    if _fernet is None and settings.ENCRYPTION_KEY:
        _fernet = Fernet(settings.ENCRYPTION_KEY.encode())
    return _db


def db():
    return _db if _db is not None else init()


def verify_token(id_token: str) -> str:
    """Return the uid for a Firebase ID token, or raise."""
    from firebase_admin import auth
    decoded = auth.verify_id_token(id_token)
    return decoded["uid"]


async def save_mt_account(uid: str, account_id: str):
    db().collection("bridge").document(uid).set(
        {"mtAccountId": account_id}, merge=True)


async def get_mt_account(uid: str):
    doc = db().collection("bridge").document(uid).get()
    return doc.to_dict().get("mtAccountId") if doc.exists else None


# ---- throttled, non-blocking status writes (protects Firestore quota and the
# event loop: a slow/failed write must never stop the trading robot) ----
_VOLATILE = {"balance", "equity", "todayPnl"}
_HEARTBEAT_SEC = 120
_sent: dict = {}          # path -> (last payload, last write time)
_pause_until = 0.0        # after a quota error, skip writes for a while


async def _status_write(path: tuple, data: dict):
    global _pause_until
    import asyncio, time
    now = time.time()
    prev, t = _sent.get(path, ({}, 0.0))
    merged = {**prev, **data}
    changed = any(prev.get(k) != v for k, v in data.items() if k not in _VOLATILE)
    if not changed and now - t < _HEARTBEAT_SEC:
        _sent[path] = (merged, t)
        return
    if now < _pause_until and "enabled" not in data:
        _sent[path] = (merged, t)
        return
    payload = {k: v for k, v in merged.items() if k != "updatedAt"} if not changed else dict(data)
    if changed:
        payload.update({k: merged[k] for k in _VOLATILE if k in merged})
    payload["updatedAt"] = firestore.SERVER_TIMESTAMP

    def _w():
        ref = db()
        for i, part in enumerate(path):
            ref = ref.collection(part) if i % 2 == 0 else ref.document(part)
        ref.set(payload, merge=True, timeout=8, retry=None)
    try:
        await asyncio.wait_for(asyncio.to_thread(_w), 10)
        _sent[path] = (merged, now)
    except Exception as e:
        _sent[path] = (merged, t)
        if "429" in str(e) or "Quota" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
            _pause_until = now + 300
        print(f"status write skipped {path[-1]}: {str(e)[:120]}", flush=True)


async def update_bot_status(uid: str, data: dict):
    await _status_write(("bots", uid), dict(data))


def encrypt(secret: str) -> str:
    if not _fernet:
        raise RuntimeError("ENCRYPTION_KEY not set")
    return _fernet.encrypt(secret.encode()).decode()


def decrypt(token: str) -> str:
    if not _fernet:
        raise RuntimeError("ENCRYPTION_KEY not set")
    return _fernet.decrypt(token.encode()).decode()


async def get_bot_status(uid: str) -> dict:
    doc = db().collection("bots").document(uid).get()
    return doc.to_dict() or {} if doc.exists else {}


def get_user(uid: str) -> dict:
    doc = db().collection("users").document(uid).get()
    return (doc.to_dict() or {}) if doc.exists else {}


# ---------- multiple broker accounts (owner) ----------
async def add_account(uid: str, account_id: str, login: str, server: str):
    db().collection("bridge").document(uid).set(
        {"accounts": {account_id: {"login": str(login), "server": server}}}, merge=True)


async def list_accounts(uid: str) -> dict:
    """{mt_account_id: {login, server}} for every linked account of uid."""
    doc = db().collection("bridge").document(uid).get()
    d = doc.to_dict() if doc.exists else {}
    out = dict(d.get("accounts") or {})
    if d.get("mtAccountId") and d["mtAccountId"] not in out:
        out[d["mtAccountId"]] = {"login": "", "server": ""}
    return out


async def remove_account(uid: str, account_id: str):
    from google.cloud.firestore_v1 import DELETE_FIELD
    ref = db().collection("bridge").document(uid)
    d = (ref.get().to_dict() or {})
    upd = {f"accounts.{account_id}": DELETE_FIELD}
    if d.get("mtAccountId") == account_id:
        upd["mtAccountId"] = DELETE_FIELD
    ref.update(upd)
    db().collection("bots").document(uid).collection("accounts").document(account_id).delete()


async def update_account_status(uid: str, account_id: str, data: dict):
    await _status_write(("bots", uid, "accounts", account_id), dict(data))


async def get_account_status(uid: str, account_id: str) -> dict:
    doc = db().collection("bots").document(uid).collection("accounts").document(account_id).get()
    return (doc.to_dict() or {}) if doc.exists else {}
