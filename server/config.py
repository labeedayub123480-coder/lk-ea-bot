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
    FX_BALANCE_PER_001 = float(os.environ.get("FX_BALANCE_PER_001", "300"))  # 0.01 lot per $300
    FX_STRATS = os.environ.get("FX_STRATS", "M5B")   # comma list: M5, H4, D1
    SAR_DIST = float(os.environ.get("SAR_DIST", "0.00015"))  # trailing distance as a share of price (video: ~0.65 on gold)
    SAR_LOT = float(os.environ.get("SAR_LOT", "0.1"))
    FX_MIN_BALANCE = float(os.environ.get("FX_MIN_BALANCE", "100"))
    MIN_DEPOSIT = float(os.environ.get("MIN_DEPOSIT", "100"))

    # Hard safety caps the server ALWAYS enforces, whatever the app sends.
    MAX_RISK_PERCENT = float(os.environ.get("MAX_RISK_PERCENT", "3.0"))
    DAILY_LOSS_LOCK_PERCENT = float(os.environ.get("DAILY_LOSS_LOCK", "10.0"))
    MIN_RR = float(os.environ.get("MIN_RR", "1.5"))          # min reward:risk
    MAX_TRADES_PER_DAY = int(os.environ.get("MAX_TRADES_DAY", "30"))

    # Member daily rules: stop for the day at +10% profit or -5% loss.
    MEMBER_DAILY_TARGET = float(os.environ.get("MEMBER_DAILY_TARGET", "10"))
    MEMBER_DAILY_LOSS = float(os.environ.get("MEMBER_DAILY_LOSS", "5"))

    # Owner grid system (no daily limits, no max trades).
    GRID_STEP = float(os.environ.get("GRID_STEP", "1.0"))          # price distance between levels ($ on gold)
    GRID_LEVELS = int(os.environ.get("GRID_LEVELS", "10"))          # levels each side
    GRID_MAX_LOT = float(os.environ.get("GRID_MAX_LOT", "0.32"))    # lot cap per order
    GRID_SL_STEPS = float(os.environ.get("GRID_SL_STEPS", "2"))     # initial SL = 2 steps
    GRID_TRAIL_STEPS = float(os.environ.get("GRID_TRAIL_STEPS", "1.5"))  # SL trails 1.5 steps behind price
    GRID_REFRESH_MIN = float(os.environ.get("GRID_REFRESH_MIN", "30"))   # rebuild idle ladder after 30 min

    # WhatsApp support number shown in the app / support bot.
    SUPPORT_WHATSAPP = os.environ.get("SUPPORT_WHATSAPP", "+923106000777")


settings = Settings()
