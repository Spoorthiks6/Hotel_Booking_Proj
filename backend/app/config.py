import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    mongodb_uri: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    mongodb_database: str = os.getenv("MONGODB_DATABASE", "hotel_booking")
    postgres_host: str = os.getenv("POSTGRES_HOST", "localhost")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    postgres_database: str = os.getenv("POSTGRES_DB", "hotel_booking")
    postgres_user: str = os.getenv("POSTGRES_USER", "hotel_booking")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "")
    jwt_secret: str = os.getenv("JWT_SECRET", "")
    jwt_expiry_minutes: int = int(os.getenv("JWT_EXPIRY_MINUTES", "10080"))
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "")
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    google_redirect_uri: str = os.getenv(
        "GOOGLE_REDIRECT_URI",
        "http://localhost:8000/api/auth/google/callback",
    )
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
    oauth_session_secret: str = os.getenv("OAUTH_SESSION_SECRET", "")
    analytics_sync_interval_seconds: int = int(
        os.getenv("ANALYTICS_SYNC_INTERVAL_SECONDS", "15")
    )
    ml_model_dir: str = os.getenv(
        "ML_MODEL_DIR",
        str(Path(__file__).resolve().parent / "ml" / "models"),
    )
    ai_provider: str = os.getenv("AI_PROVIDER", "openai").lower()
    ai_api_key: str = os.getenv("AI_API_KEY", "")
    ai_api_url: str = os.getenv(
        "AI_API_URL",
        "https://api.openai.com/v1/chat/completions",
    )
    ai_model: str = os.getenv("AI_MODEL", "gpt-4o-mini")
    ai_timeout_seconds: float = float(os.getenv("AI_TIMEOUT_SECONDS", "20"))
    ai_rate_limit_per_minute: int = int(os.getenv("AI_RATE_LIMIT_PER_MINUTE", "10"))
    ai_cache_ttl_seconds: int = int(os.getenv("AI_CACHE_TTL_SECONDS", "300"))
    aws_region: str = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", ""))
    s3_bucket: str = os.getenv("S3_BUCKET", "")
    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    )


settings = Settings()
