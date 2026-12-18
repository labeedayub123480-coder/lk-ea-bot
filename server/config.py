"""Server configuration for the LK EA BOT trading bridge.

All real secrets come from environment variables — never hard-coded,
never sent to the phone. Set these in your host (Render/Railway/VPS).
"""
import os


class Settings:
    # MetaApi (https://metaapi.cloud) — the cloud MT4/MT5 execution service
    METAAPI_TOKEN = os.environ.get("METAAPI_TOKEN", "")
    METAAPI_REGION = os.environ.get("METAAPI_REGION", "new-york")

    # Firebase Admin — paste the service-account JSON into this env var
    FIREBASE_CREDENTIALS = os.environ.get("FIREBASE_CREDENTIALS", "")
    FIREBASE_PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID", "")

    # Key used to encrypt stored broker passwords at rest (Fernet key).
    # Generate once:  python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY", "")

    # Optional: Anthropic / OpenAI key for the AI chart scanner
    AI_API_KEY = os.environ.get("AI_API_KEY", "")

    # Owner UID — this account has NO limits (any deposit, $1 or $1000).
    # Put your own Firebase UID here (same one as lib/config.dart ownerUid).
    OWNER_UID = os.environ.get("OWNER_UID", "")

    # Minimum account balance required for members to run the robot.
    MIN_DEPOSIT = float(os.environ.get("MIN_DEPOSIT", "100"))

    # Hard safety caps the server ALWAYS enforces, whatever the app sends.
    MAX_RISK_PERCENT = float(os.environ.get("MAX_RISK_PERCENT", "3.0"))
    DAILY_LOSS_LOCK_PERCENT = float(os.environ.get("DAILY_LOSS_LOCK", "10.0"))
    MIN_RR = float(os.environ.get("MIN_RR", "1.5"))          # min reward:risk
    MAX_TRADES_PER_DAY = int(os.environ.get("MAX_TRADES_DAY", "30"))


settings = Settings()
