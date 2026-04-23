from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ERPNext Database (READ-ONLY)
    ERPNEXT_DB_HOST: str = "erp-dev-db-1"
    ERPNEXT_DB_PORT: int = 3306
    ERPNEXT_DB_USER: str = "erpnext"
    ERPNEXT_DB_PASSWORD: str
    ERPNEXT_DB_NAME: str = "_0c0679ad719b9491"

    # Asset Sanitation Database (CUD — FastAPI only)
    ASSET_SANITATION_DB_HOST: str = "erp-custom-db"
    ASSET_SANITATION_DB_PORT: int = 3306
    ASSET_SANITATION_DB_NAME: str = "asset_sanitation"
    ASSET_SANITATION_DB_USER: str = "ass_user"
    ASSET_SANITATION_DB_PASSWORD: str = "ass_user_pass"

    # API Settings
    API_TITLE: str = "ERP Custom Apps API"
    API_VERSION: str = "1.0.0"

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()
