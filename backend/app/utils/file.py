import os
import uuid
from pathlib import Path

from app.config import BACKEND_DIR, UPLOAD_FOLDER


def resolve_path(stored_path):
    """
    Turn the file_path saved in the database into a real path on disk.
    Older rows store "uploads/abc.pdf" (relative to the backend folder).
    """
    if not stored_path:
        return None
    path = Path(stored_path)
    return path if path.is_absolute() else BACKEND_DIR / path


def remove_file(stored_path):
    """Delete a saved upload. Never crashes (Windows can lock open files)."""
    path = resolve_path(stored_path)
    try:
        if path and path.exists():
            os.remove(path)
    except OSError as e:
        print(f"Could not delete file {path}: {e}")


def save_file(file, max_size):
    """
    Save an uploaded file in small pieces (so a big file never sits fully
    in memory). Returns None and removes the partial file if it is too big.
    """
    UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
    extension = os.path.splitext(file.filename)[1].lower()
    unique_filename = f"{uuid.uuid4()}{extension}"
    full_path = UPLOAD_FOLDER / unique_filename

    size = 0
    with open(full_path, "wb") as buffer:
        while piece := file.file.read(1024 * 1024):  # 1 MB at a time
            size += len(piece)
            if size > max_size:
                break
            buffer.write(piece)

    if size > max_size:
        remove_file(full_path)
        return None

    # Save the path relative to the backend folder ("uploads/abc.pdf"), so the
    # project still works if you move or rename the project folder.
    try:
        stored = full_path.relative_to(BACKEND_DIR).as_posix()
    except ValueError:
        stored = str(full_path)

    return {
        "file_path": stored,
        "full_path": str(full_path),
        "stored_filename": unique_filename,
        "original_filename": file.filename,
        "size": size,
    }
