from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    # MongoDB
    MONGODB_URI: str = "mongodb://localhost:27017"
    DB_NAME: str = "splitllm"
    # Disable during hosting cutover to preserve existing data and indexes.
    INITIALIZE_DATABASE: bool = True

    # Firebase Authentication. Admin credential stays server-side and must be
    # for this project; accepts raw service-account JSON or its base64 encoding.
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_SERVICE_ACCOUNT_KEY: str = ""

    # ── PayPal settlements (PayPal AI Hackathon entry) ─────────────────
    # Standard REST app credentials from the PayPal Developer Dashboard
    # (developer.paypal.com). Sandbox first; switch PAYPAL_ENVIRONMENT to
    # "live" only with live credentials. Empty = PayPal settlements are
    # unavailable (the endpoints return 503) — the rest of the app is
    # unaffected. WEBHOOK_ID comes from the webhook registered in the
    # dashboard; RETURN_URL / CANCEL_URL are the frontend pages PayPal
    # sends the payer back to after approval / cancellation.
    PAYPAL_CLIENT_ID: str = ""
    PAYPAL_CLIENT_SECRET: str = ""
    PAYPAL_ENVIRONMENT: str = "sandbox"
    PAYPAL_WEBHOOK_ID: str = ""
    PAYPAL_RETURN_URL: str = ""
    PAYPAL_CANCEL_URL: str = ""

    # One server-side OpenRouter key; choose task-specific model IDs explicitly.
    LLM_ENABLED: bool = False
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_TEXT_MODEL: str = ""
    OPENROUTER_RECEIPT_MODEL: str = ""

    # Currency / FX
    DEFAULT_CURRENCY: str = "INR"
    # External FX endpoint (user-managed: historic backfill + twice-daily live
    # rates). Leave empty until it exists; see fx_service for the contract.
    FX_API_URL: str = ""

    # ZeptoMail (transactional email)
    ZEPTOMAIL_ENABLED: bool = False
    # India DC: https://api.zeptomail.in ; global: https://api.zeptomail.com
    ZEPTOMAIL_API_URL: str = "https://api.zeptomail.in"
    ZEPTOMAIL_TOKEN: str = ""
    ZEPTOMAIL_FROM_ADDRESS: str = "noreply@splitllm.com"
    ZEPTOMAIL_FROM_NAME: str = "SplitLLM"

    # Zoho Mail (SMTP alternative to ZeptoMail)
    ZOHO_MAIL_PASSWORD: str = ""

    # Public URL of the web app (used in email links)
    APP_BASE_URL: str = "https://splitllm.com"

    # ─── App version / update prompt ────────────────────────────────────
    # Defaults for GET /version. A Mongo `app_config` doc (_id="app_version")
    # overrides these at runtime so the version can be bumped without a
    # redeploy (see the admin PUT /db/admin/app-version endpoint).
    APP_LATEST_VERSION: str = "1.0.0"
    APP_LATEST_BUILD: int = 1
    # Clients older than this are forced to update (hard gate).
    APP_MIN_SUPPORTED_VERSION: str = "0.0.0"
    # Where each platform sends users to get the new build.
    APP_ANDROID_URL: str = ""  # Play listing or hosted APK
    APP_IOS_URL: str = ""  # App Store / TestFlight
    APP_UPDATE_NOTES: str = ""

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8080,http://localhost:5000,http://localhost:8081,http://localhost:52345,http://localhost:52346,http://localhost:52347,http://localhost:52348,http://localhost:52349,http://localhost:52350"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8081
    # Cloudflare Cron owns scheduled work when containers scale to zero.
    RUN_BACKGROUND_JOBS: bool = True
    MAINTENANCE_SECRET: str = ""
    REQUIRE_AUTH_DELETION: bool = False

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
