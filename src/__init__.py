"""Analysis of the ruble exchange rate around major sanctions events."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
OUTPUTS = PROJECT_ROOT / "outputs"

for _p in (DATA_RAW, DATA_PROCESSED, OUTPUTS):
    _p.mkdir(parents=True, exist_ok=True)
