from pathlib import Path

from app.core.config import settings
from app.db.base import Base
from app.db.session import engine
from app.models import chat, document


def _ensure_sqlite_directory() -> None:
    if not settings.database_url.startswith("sqlite"):
        return

    db_path = settings.database_url.replace("sqlite:///", "", 1)
    path = Path(db_path)
    if not path.is_absolute():
        path = settings.backend_dir / path
    path.parent.mkdir(parents=True, exist_ok=True)


def init_db() -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    _ensure_sqlite_directory()
    Base.metadata.create_all(bind=engine)
