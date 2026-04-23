from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import get_settings

settings = get_settings()

# ERPNext Database (READ-ONLY)
ERPNEXT_ENGINE = create_engine(
    f"mysql+pymysql://{settings.ERPNEXT_DB_USER}:{settings.ERPNEXT_DB_PASSWORD}"
    f"@{settings.ERPNEXT_DB_HOST}:{settings.ERPNEXT_DB_PORT}/{settings.ERPNEXT_DB_NAME}",
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    pool_recycle=3600,
)

ERPNEXT_SESSION = sessionmaker(bind=ERPNEXT_ENGINE, autocommit=False, autoflush=False)

# Asset Sanitation Database (CUD)
SANITATION_ENGINE = create_engine(
    f"mysql+pymysql://{settings.ASSET_SANITATION_DB_USER}:{settings.ASSET_SANITATION_DB_PASSWORD}"
    f"@{settings.ASSET_SANITATION_DB_HOST}:{settings.ASSET_SANITATION_DB_PORT}/{settings.ASSET_SANITATION_DB_NAME}",
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    pool_recycle=3600,
)

SANITATION_SESSION = sessionmaker(bind=SANITATION_ENGINE, autocommit=False, autoflush=False)


def get_erpnext_db() -> Session:
    """Dependency for ERPNext read-only endpoints."""
    db = ERPNEXT_SESSION()
    try:
        yield db
    finally:
        db.close()


def get_sanitation_db() -> Session:
    """Dependency for Asset Sanitation CUD endpoints."""
    db = SANITATION_SESSION()
    try:
        yield db
    finally:
        db.close()
