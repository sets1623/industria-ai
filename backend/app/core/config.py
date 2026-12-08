from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "INDUSTRIA AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "development-only-change-before-deployment"

    DATABASE_URL: str = ""

    MAX_UPLOAD_SIZE_MB: int = 100

    CORS_ORIGINS: str = (
        "http://localhost:8000,"
        "https://didactic-broccoli-77v5594g94pcx4w6-9000.app.github.dev"
    )

    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "openrouter/free"

    STORAGE_BACKEND: str = "local"
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "industria-uploads"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    @property
    def cors_origins(self):
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    def validate_runtime_config(self) -> None:
        if self.APP_ENV.strip().lower() != "production":
            return

        if self.DEBUG:
            raise ValueError("DEBUG must be false in production.")

        if (
            self.SECRET_KEY.strip() == "development-only-change-before-deployment"
            or len(self.SECRET_KEY.strip()) < 32
        ):
            raise ValueError(
                "Production SECRET_KEY must be a private value "
                "with at least 32 characters."
            )

        origins = self.cors_origins
        if not origins or any(
            urlsplit(origin).scheme != "https"
            or not urlsplit(origin).netloc
            or urlsplit(origin).path
            for origin in origins
        ):
            raise ValueError(
                "Production CORS_ORIGINS must contain valid HTTPS origins."
            )


settings = Settings()
