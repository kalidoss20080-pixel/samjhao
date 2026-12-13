import os
from pathlib import Path
from pydantic import BaseModel


BASE_DIR = Path(__file__).resolve().parent.parent
DEV_FALLBACK_SECRET = "samjhao-dev-secret-change-in-production-code-pirates"


def _normalize_database_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg2" not in url:
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def _parse_bool(val: str | None, default: bool) -> bool:
    if val is None or val.strip() == "":
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


class Settings(BaseModel):
    app_name: str = os.getenv("APP_NAME", "SAMJHAO")
    app_env: str = os.getenv("APP_ENV", "development").lower()
    secret_key: str = os.getenv("SECRET_KEY", DEV_FALLBACK_SECRET)
    algorithm: str = "HS256"
    access_token_expire_minutes: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720")
    )
    cors_origins: list[str] = [
        o.strip()
        for o in (
            os.getenv("CORS_ORIGINS")
            or "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,https://samjhao-web.vercel.app"
        ).split(",")
        if o.strip()
    ]

    enable_demo_seed: bool = _parse_bool(
        os.getenv("ENABLE_DEMO_SEED"),
        default=os.getenv("APP_ENV", "development").lower() != "production",
    )
    initial_admin_username: str = os.getenv("INITIAL_ADMIN_USERNAME", "")
    initial_admin_password: str = os.getenv("INITIAL_ADMIN_PASSWORD", "")
    initial_admin_email: str = os.getenv("INITIAL_ADMIN_EMAIL", "admin@samjhao.local")

    database_url: str = _normalize_database_url(
        os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'samjhao.db'}")
    )
    upload_dir: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "storage" / "uploads")))
    generated_dir: Path = Path(
        os.getenv("GENERATED_DIR", str(BASE_DIR / "storage" / "generated"))
    )
    file_retention_days: int = int(os.getenv("FILE_RETENTION_DAYS", "7"))
    cloud_storage_provider: str = os.getenv("CLOUD_STORAGE_PROVIDER", "local").lower()
    s3_bucket_name: str = os.getenv("S3_BUCKET_NAME", "")
    s3_endpoint_url: str = os.getenv("S3_ENDPOINT_URL", "")
    s3_access_key_id: str = os.getenv("S3_ACCESS_KEY_ID", "")
    s3_secret_access_key: str = os.getenv("S3_SECRET_ACCESS_KEY", "")
    s3_region: str = os.getenv("S3_REGION", "auto")

    ocr_engine: str = os.getenv("OCR_ENGINE", "easyocr").lower()
    ocr_confidence_threshold: float = float(
        os.getenv("OCR_CONFIDENCE_THRESHOLD", "0.70")
    )

    llm_provider: str = os.getenv("LLM_PROVIDER", "local_rule_grounded")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")

    embedding_model: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    rag_similarity_threshold: float = float(
        os.getenv("RAG_SIMILARITY_THRESHOLD", "0.32")
    )

    bhashini_api_key: str = os.getenv("BHASHINI_API_KEY", "")
    bhashini_user_id: str = os.getenv("BHASHINI_USER_ID", "")

    sms_provider: str = os.getenv("SMS_PROVIDER", "simulator")
    twilio_account_sid: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    twilio_auth_token: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    twilio_from_number: str = os.getenv("TWILIO_FROM_NUMBER", "")

    def validate_production_settings(self) -> None:
        if self.app_env != "production":
            return
        if not self.secret_key or self.secret_key == DEV_FALLBACK_SECRET or len(self.secret_key) < 24:
            raise RuntimeError(
                "Production startup blocked: set a strong SECRET_KEY (at least 24 chars) in environment variables."
            )
        if self.database_url.startswith("sqlite"):
            raise RuntimeError(
                "Production startup blocked: configure DATABASE_URL to Managed PostgreSQL."
            )
        if self.cloud_storage_provider == "s3" and (
            not self.s3_bucket_name or not self.s3_access_key_id or not self.s3_secret_access_key
        ):
            raise RuntimeError(
                "Production startup blocked: CLOUD_STORAGE_PROVIDER=s3 requires S3_BUCKET_NAME, S3_ACCESS_KEY_ID, and S3_SECRET_ACCESS_KEY."
            )


settings = Settings()
settings.upload_dir.mkdir(parents=True, exist_ok=True)
settings.generated_dir.mkdir(parents=True, exist_ok=True)
