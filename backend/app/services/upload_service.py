from contextlib import contextmanager
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile
from typing import Iterator

from app.core.config import settings


PROJECT_ROOT = Path(__file__).resolve().parents[3]
UPLOAD_DIR = PROJECT_ROOT / "storage" / "uploads"
if settings.STORAGE_BACKEND.strip().lower() == "local":
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

_supabase_client = None


def _safe_key(filename: str) -> str:
    if (
        not filename
        or Path(filename).name != filename
        or "/" in filename
        or "\\" in filename
        or ".." in filename
    ):
        raise ValueError("Invalid stored filename.")
    return filename


def _backend() -> str:
    backend = settings.STORAGE_BACKEND.strip().lower()

    if backend not in {"local", "supabase"}:
        raise RuntimeError("Unsupported storage backend.")

    if backend == "supabase":
        if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
            raise RuntimeError("Supabase storage credentials are missing.")

    return backend


def _get_supabase():
    global _supabase_client

    if _supabase_client is None:
        from supabase import create_client

        _supabase_client = create_client(
            settings.SUPABASE_URL,
            settings.SUPABASE_SERVICE_ROLE_KEY,
        )

    return _supabase_client


def upload_file(
    source_path: Path,
    stored_filename: str,
    content_type: str,
) -> None:
    key = _safe_key(stored_filename)
    source = Path(source_path)

    if not source.is_file():
        raise FileNotFoundError("Upload source file not found.")

    if _backend() == "local":
        destination = UPLOAD_DIR / key
        copyfile(source, destination)
        return

    bucket = _get_supabase().storage.from_(
        settings.SUPABASE_STORAGE_BUCKET
    )

    with source.open("rb") as file_handle:
        bucket.upload(
            path=key,
            file=file_handle,
            file_options={
                "content-type": content_type,
                "upsert": "false",
            },
        )


@contextmanager
def get_file_path(stored_filename: str) -> Iterator[Path]:
    key = _safe_key(stored_filename)

    if _backend() == "local":
        path = UPLOAD_DIR / key

        if not path.is_file():
            raise FileNotFoundError("Stored file not found.")

        yield path
        return

    data = _get_supabase().storage.from_(
        settings.SUPABASE_STORAGE_BUCKET
    ).download(key)

    temporary_path = None

    try:
        with NamedTemporaryFile(
            mode="wb",
            suffix=Path(key).suffix,
            delete=False,
        ) as temporary_file:
            temporary_file.write(data)
            temporary_path = Path(temporary_file.name)

        yield temporary_path

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def delete_file(stored_filename: str) -> None:
    key = _safe_key(stored_filename)

    if _backend() == "local":
        path = UPLOAD_DIR / key
        if path.exists():
            path.unlink()
        return

    _get_supabase().storage.from_(
        settings.SUPABASE_STORAGE_BUCKET
    ).remove([key])
