"""Download the raw sources into data/raw (cached)."""

from pathlib import Path

import requests

from rentmodel.sources import ENTITIES_URL, POPULATION_URL, RENT_URL

RAW_DIR = Path("data/raw")
FILES = {
    "rent.csv": RENT_URL,
    "entities.csv": ENTITIES_URL,
    "population.json": POPULATION_URL,
}


def download(url: str, path: Path, force: bool = False) -> Path:
    """Fetch `url` into `path` unless it is already there. Writes atomically."""
    if path.exists() and not force:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(url, timeout=180)
    resp.raise_for_status()
    if not resp.content:
        raise RuntimeError(f"empty response from {url}")
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(resp.content)
    tmp.replace(path)
    return path


def fetch_all(raw_dir: Path = RAW_DIR, force: bool = False) -> dict[str, Path]:
    return {name: download(url, raw_dir / name, force) for name, url in FILES.items()}


if __name__ == "__main__":
    for name, path in fetch_all(force=True).items():
        print(f"{name}: {path.stat().st_size / 1e6:.1f} MB")
