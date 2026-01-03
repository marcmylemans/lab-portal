from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None)

    DATABASE_URL: str
    REDIS_URL: str

    DEV_BYPASS_MEMBERSHIP: bool = False

    JWT_SECRET: str
    JWT_ISSUER: str = "lab-portal"

    LABCTL_PATH: str = "/labctl"

    # Optional Guacamole
    GUAC_BASE_URL: str | None = None
    GUAC_ADMIN_USER: str | None = None
    GUAC_ADMIN_PASS: str | None = None
    GUAC_DATASOURCE: str = "postgresql"

settings = Settings()
