from pathlib import Path
import re


BACKEND_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BACKEND_DIR / "outputs"
UPLOADS_DIR = BACKEND_DIR / "uploads"
SAMPLE_FILES_DIR = BACKEND_DIR / "sample_files"
VECTOR_DB_PATH = BACKEND_DIR / "vector_db" / "faiss_index"

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def sanitize_filename(raw_name: str, fallback: str = "document") -> str:
    """Return a filesystem-safe basename without directory traversal."""
    normalized = (raw_name or "").replace("\\", "/").strip()
    basename = Path(normalized).name if normalized else ""
    cleaned = _INVALID_FILENAME_CHARS.sub("_", basename).strip(" .")
    if not cleaned or cleaned in {".", ".."}:
        return fallback
    return cleaned


def resolve_output_filepath(output_path: str, default_title: str, extension: str) -> Path:
    """Resolve a safe output file path inside AI-Backend/outputs."""
    ext = extension if extension.startswith(".") else f".{extension}"
    raw_name = output_path.strip() if output_path and output_path.strip() else default_title
    safe_name = sanitize_filename(raw_name)

    path = Path(safe_name)
    if path.suffix.lower() != ext.lower():
        path = path.with_suffix(ext)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    resolved_dir = OUTPUT_DIR.resolve()
    resolved_path = (resolved_dir / path.name).resolve()
    if not resolved_path.is_relative_to(resolved_dir):
        raise ValueError(f"Invalid output path: {output_path}")
    return resolved_path


def resolve_allowed_file(file_ref: str) -> Path:
    """
    Resolve a user-supplied filename or path strictly within allowed directories
    (uploads, outputs, or sample_files). Raises ValueError on traversal or
    disallowed paths, and FileNotFoundError if the file does not exist.
    """
    raw = (file_ref or "").strip()
    if not raw:
        raise ValueError("Empty file path.")

    allowed_dirs = [
        UPLOADS_DIR.resolve(),
        OUTPUT_DIR.resolve(),
        SAMPLE_FILES_DIR.resolve(),
    ]

    candidate = Path(raw.replace("\\", "/"))
    if ".." in candidate.parts:
        raise ValueError("Directory traversal is not allowed.")

    if candidate.is_absolute():
        resolved = candidate.resolve()
        if not any(resolved.is_relative_to(d) for d in allowed_dirs):
            raise ValueError("Access to paths outside uploads/outputs/sample_files is not allowed.")
        if not resolved.is_file():
            raise FileNotFoundError(f"File not found: {raw}")
        return resolved

    # Relative path: check against backend root or by basename inside allowed dirs
    backend_candidate = (BACKEND_DIR / candidate).resolve()
    if any(backend_candidate.is_relative_to(d) for d in allowed_dirs) and backend_candidate.is_file():
        return backend_candidate

    safe_name = sanitize_filename(raw, fallback="")
    if not safe_name or safe_name != Path(raw.replace("\\", "/")).name:
        raise ValueError(f"Invalid file reference: {raw}")

    for base_dir in allowed_dirs:
        in_dir = (base_dir / safe_name).resolve()
        if in_dir.is_relative_to(base_dir) and in_dir.is_file():
            return in_dir

    raise FileNotFoundError(f"File not found in uploads, outputs, or sample_files: {raw}")

