"""docs/bench/README.md lists every dated bench folder, and never a privately supplied one."""

import hashlib
import re
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / "docs" / "bench"
# Folders that stay private, by the sha256 of their name, so this public test does not name them.
PRIVATE_SHA256 = {"1f9239fc0e65c9366d9cc17d7f096c5093969500c511ff8f076efd59951cfef7"}


def _private(name: str) -> bool:
    return hashlib.sha256(name.encode("utf-8")).hexdigest() in PRIVATE_SHA256


def test_index_lists_every_dated_folder_and_no_private_one():
    index = (BENCH / "README.md").read_text(encoding="utf-8")
    folders = sorted(p.name for p in BENCH.iterdir() if p.is_dir() and re.match(r"\d{4}-\d{2}-\d{2}-", p.name))
    listed = re.findall(r"^\| \[`([^`]+)`\]", index, flags=re.M)
    assert not any(_private(w) for w in re.findall(r"[\w.-]+", index))
    assert listed == [f for f in folders if not _private(f)]
