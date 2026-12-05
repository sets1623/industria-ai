from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_NAME: str = "INDUSTRIA AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "development-only-change-before-deployment"
    DATABASE_URL: str = ""
    MAX_UPLOAD_SIZE_MB: int = 100
    CORS_ORIGINS: str = "http://localhost:8000,https://didactic-broccoli-77v5594g94pcx4w6-9000.app.github.dev"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "openrouter/free"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

    @property
    def cors_origins(self):
        return [x.strip() for x in self.CORS_ORIGINS.split(",") if x.strip()]

settings = Settings()

