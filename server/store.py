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


async def update_bot_status(uid: str, data: dict):
    data["updatedAt"] = firestore.SERVER_TIMESTAMP
    db().collection("bots").document(uid).set(data, merge=True)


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
    data["updatedAt"] = firestore.SERVER_TIMESTAMP
    db().collection("bots").document(uid).collection("accounts").document(account_id).set(data, merge=True)


async def get_account_status(uid: str, account_id: str) -> dict:
    doc = db().collection("bots").document(uid).collection("accounts").document(account_id).get()
    return (doc.to_dict() or {}) if doc.exists else {}
