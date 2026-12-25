"""Download and verify the official Open University Learning Analytics Dataset (OULAD)."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import requests

from src.config import DATA_RAW_DIR, EXPECTED_OULAD_FILES, OULAD_URLS, ensure_directories


def sha256_file(path: Path) -> str:
    """Return SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def missing_files(target_dir: Path = DATA_RAW_DIR) -> list[str]:
    """Return list of expected OULAD CSV filenames missing from target_dir."""
    return [name for name in EXPECTED_OULAD_FILES if not (target_dir / name).is_file()]


def extract_oulad_zip(zip_path: Path, target_dir: Path = DATA_RAW_DIR) -> None:
    """Extract only expected OULAD CSV files (flattening nested folders if any)."""
    target_dir.mkdir(parents=True, exist_ok=True)
    expected = set(EXPECTED_OULAD_FILES)
    with zipfile.ZipFile(zip_path, "r") as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            basename = Path(member.filename).name
            if basename in expected:
                dest = target_dir / basename
                with archive.open(member, "r") as src, dest.open("wb") as dst:
                    dst.write(src.read())
            elif basename.lower().endswith(".zip"):
                nested_zip = target_dir / basename
                with archive.open(member, "r") as src, nested_zip.open("wb") as dst:
                    dst.write(src.read())
                extract_oulad_zip(nested_zip, target_dir)
                nested_zip.unlink(missing_ok=True)


def download_oulad(force: bool = False, timeout: int = 120) -> Path:
    """Download and extract OULAD into DATA_RAW_DIR if not already present."""
    ensure_directories()
    if not force and not missing_files(DATA_RAW_DIR):
        print(f"OULAD already present in {DATA_RAW_DIR}")
        return DATA_RAW_DIR

    zip_path = DATA_RAW_DIR / "oulad_download.zip"
    last_error: Exception | None = None

    headers = {"User-Agent": "Mozilla/5.0 (compatible; OULAD-ML-Project/1.0)"}
    for url in OULAD_URLS:
        try:
            print(f"Downloading OULAD from {url} ...")
            with requests.get(
                url, stream=True, timeout=timeout, allow_redirects=True, headers=headers
            ) as resp:
                resp.raise_for_status()
                with zip_path.open("wb") as out:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            out.write(chunk)
            if not zipfile.is_zipfile(zip_path):
                raise ValueError(f"Downloaded file from {url} is not a valid ZIP archive.")
            extract_oulad_zip(zip_path, DATA_RAW_DIR)
            still_missing = missing_files(DATA_RAW_DIR)
            if still_missing:
                raise FileNotFoundError(f"Missing expected files after extraction: {still_missing}")
            zip_path.unlink(missing_ok=True)
            print(f"Successfully downloaded and extracted OULAD to {DATA_RAW_DIR}")
            return DATA_RAW_DIR
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            print(f"Attempt failed for {url}: {exc}")
            zip_path.unlink(missing_ok=True)

    raise RuntimeError(f"Failed to download OULAD from all mirrors. Last error: {last_error}")


def verify_oulad(target_dir: Path = DATA_RAW_DIR) -> dict[str, dict[str, object]]:
    """Return file sizes and SHA-256 digests for all 7 expected OULAD tables."""
    still_missing = missing_files(target_dir)
    if still_missing:
        raise FileNotFoundError(f"Missing OULAD files in {target_dir}: {still_missing}")
    summary: dict[str, dict[str, object]] = {}
    for name in EXPECTED_OULAD_FILES:
        path = target_dir / name
        summary[name] = {
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
    return summary


if __name__ == "__main__":
    download_oulad()
    info = verify_oulad()
    for fname, meta in info.items():
        print(f"{fname:25s} {meta['bytes']:12,d} bytes  sha256={str(meta['sha256'])[:16]}...")
