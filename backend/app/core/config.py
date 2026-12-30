import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "Área de Membros"
    API_V1_STR: str = "/api/v1"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./app.db")

    SECRET_KEY: str = os.getenv("SECRET_KEY", "supersecret-jwt-key-projeto-base-981273491")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7
    DM_ENCRYPTION_KEY: str = os.getenv("DM_ENCRYPTION_KEY", "")

    def model_post_init(self, __context) -> None:
        # Garante validade mínima de 7 dias (10080 min) mesmo se um .env legado tiver 1440 configurado
        if self.ACCESS_TOKEN_EXPIRE_MINUTES < 60 * 24 * 7:
            self.ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7

    # Pepper for password hashing (kept secret on the server)
    SECURITY_PASSWORD_PEPPER: str = os.getenv("SECURITY_PASSWORD_PEPPER", "custom-pepper-salt-projeto-base-secure-key-2026")

    # Configurações do Argon2id (padrão OWASP: 19 MiB, 2 iterações, paralelismo 1) e Semáforo de Concorrência
    ARGON2_MEMORY_COST_KIB: int = max(8192, int(os.getenv("ARGON2_MEMORY_COST_KIB", "19456")))
    ARGON2_TIME_COST: int = max(1, int(os.getenv("ARGON2_TIME_COST", "2")))
    ARGON2_PARALLELISM: int = max(1, int(os.getenv("ARGON2_PARALLELISM", "1")))
    PASSWORD_HASH_MAX_CONCURRENCY: int = max(1, int(os.getenv("PASSWORD_HASH_MAX_CONCURRENCY", "20")))
    PASSWORD_HASH_ACQUIRE_TIMEOUT_SECONDS: float = max(0.1, float(os.getenv("PASSWORD_HASH_ACQUIRE_TIMEOUT_SECONDS", "10.0")))

    # Super Admin credentials from ENV
    SUPERADMIN_EMAIL: str = os.getenv("SUPERADMIN_EMAIL", "aryarajmarketing@gmail.com")
    SUPERADMIN_PASSWORD: str = os.getenv("SUPERADMIN_PASSWORD", "SuperAdmin@2026!")
    SUPERADMIN_NAME: str = os.getenv("SUPERADMIN_NAME", "Super Admin")

    # Brevo Email API
    BREVO_API_KEY: str = os.getenv("BREVO_API_KEY", "")
    BREVO_SENDER_EMAIL: str = os.getenv("BREVO_SENDER_EMAIL", "")
    BREVO_SENDER_NAME: str = os.getenv("BREVO_SENDER_NAME", "Área de Membros")
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "")

    # Backblaze B2 / AWS S3 Configs para Backup Automático (Suporta tanto B2_* quanto BACKBLAZE_*)
    B2_ENDPOINT_URL: str = os.getenv("BACKBLAZE_ENDPOINT_URL") or os.getenv("B2_ENDPOINT_URL", "")
    B2_KEY_ID: str = os.getenv("BACKBLAZE_KEY_ID") or os.getenv("B2_KEY_ID", "")
    B2_APPLICATION_KEY: str = os.getenv("BACKBLAZE_APPLICATION_KEY") or os.getenv("B2_APPLICATION_KEY", "")
    B2_BUCKET_NAME: str = os.getenv("BACKBLAZE_BUCKET_NAME") or os.getenv("B2_BUCKET_NAME", "")
    BACKBLAZE_CDN_URL: str = os.getenv("BACKBLAZE_CDN_URL", "")
    # CDN dedicada para streaming rápido de vídeos e mídias de aulas
    VIDEO_CDN_URL: str = os.getenv("VIDEO_CDN_URL", "") or os.getenv("BACKBLAZE_CDN_URL", "")
    STREAMING_CACHE_ENABLED: bool = os.getenv("STREAMING_CACHE_ENABLED", "true").lower() in ("true", "1", "yes")
    SAME_DOMAIN_MEDIA_PROXY_ENABLED: bool = os.getenv("SAME_DOMAIN_MEDIA_PROXY_ENABLED", "true").lower() in ("true", "1", "yes")
    # Flag para otimização vetorial pgvector no PostgreSQL
    PGVECTOR_ENABLED: bool = os.getenv("PGVECTOR_ENABLED", "true").lower() in ("true", "1", "yes")
    B2_FOLDER: str = os.getenv("B2_FOLDER", "projetobase/backups/")
    B2_RETENTION_MAX: int = int(os.getenv("B2_RETENTION_MAX", "30"))

    @property
    def EFFECTIVE_B2_ENDPOINT_URL(self) -> str:
        """Retorna o endpoint do Backblaze B2, derivando automaticamente do CDN URL se B2_ENDPOINT_URL estiver vazio."""
        endpoint = (self.B2_ENDPOINT_URL or "").strip()
        if not endpoint and self.BACKBLAZE_CDN_URL:
            from urllib.parse import urlparse
            parsed = urlparse(self.BACKBLAZE_CDN_URL)
            if parsed.scheme and parsed.netloc:
                endpoint = f"{parsed.scheme}://{parsed.netloc}"
        return endpoint

    # Configurações do Worker de Verificações Periódicas
    ENABLE_INTERNAL_SCHEDULER: bool = os.getenv("ENABLE_INTERNAL_SCHEDULER", "false").lower() in ("true", "1", "yes")
    WORKER_RENEWAL_CHECK_INTERVAL_HOURS: int = int(os.getenv("WORKER_RENEWAL_CHECK_INTERVAL_HOURS", "24"))

    # Origens permitidas para CORS (separadas por vírgula ou '*' para desenvolvimento)
    CORS_ORIGINS: str = os.getenv("CORS_ORIGINS", "*")

    # Expõe /docs, /redoc e openapi.json (manter desligado em produção)
    ENABLE_API_DOCS: bool = os.getenv("ENABLE_API_DOCS", "false").lower() in ("true", "1", "yes")

    # Configurações do Pool de Conexões do Banco de Dados (PostgreSQL) otimizadas para escala
    DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", "30"))
    DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", "50"))
    DB_POOL_TIMEOUT: int = int(os.getenv("DB_POOL_TIMEOUT", "20"))
    DB_POOL_RECYCLE: int = int(os.getenv("DB_POOL_RECYCLE", "1800"))

    # Configuração do Redis para concorrência, WebSockets distribuídos e presença
    REDIS_URL: str = os.getenv("REDIS_URL", "")

    # Monitoramento de erros e performance (Sentry - Backend, Worker e Frontend via Túnel)
    SENTRY_DSN_BACKEND: str = os.getenv("SENTRY_DSN_BACKEND", "") or os.getenv("SENTRY_DSN", "")
    SENTRY_DSN_FRONTEND: str = os.getenv("SENTRY_DSN_FRONTEND", "")
    SENTRY_ENVIRONMENT: str = os.getenv("SENTRY_ENVIRONMENT", "production")
    SENTRY_TRACES_SAMPLE_RATE: float = float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.2"))
    SENTRY_REPLAYS_SESSION_SAMPLE_RATE: float = float(os.getenv("SENTRY_REPLAYS_SESSION_SAMPLE_RATE", "0.05"))
    SENTRY_REPLAYS_ON_ERROR_SAMPLE_RATE: float = float(os.getenv("SENTRY_REPLAYS_ON_ERROR_SAMPLE_RATE", "1.0"))

    model_config = SettingsConfigDict(case_sensitive=True)

settings = Settings()
