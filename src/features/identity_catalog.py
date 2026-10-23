"""Load locally bundled and individually attributed Kimim Ben photo cards."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from src.games.identity_game import normalize

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "assets" / "identity_game" / "catalog.json"


def card_path(card: dict, *, root: Path = ROOT) -> Path:
    root = Path(root).resolve()
    path = (root / str(card["image"])).resolve()
    if not path.is_relative_to(root / "assets"):
        raise ValueError("identity_image_path_invalid")
    return path


def _valid(card: dict, *, root: Path) -> bool:
    required = ("id", "category", "name", "aliases", "clues", "image", "sha256",
                "source_url", "author", "license", "license_url")
    if not all(card.get(field) for field in required):
        return False
    if str(card["license"]).startswith("CC BY") and card["author"] == "Wikimedia Commons contributor":
        return False
    if card["category"] not in {"profession", "celebrity"}:
        return False
    if len(card["clues"]) != 5 or not all(4 <= len(str(clue)) <= 160 for clue in card["clues"]):
        return False
    answers = {normalize(card["name"]), *(normalize(alias) for alias in card["aliases"])}
    if not all(answer for answer in answers):
        return False
    if any(answer in normalize(clue) for answer in answers for clue in card["clues"] if len(answer) > 3):
        return False
    if not str(card["source_url"]).startswith("https://commons.wikimedia.org/wiki/File:"):
        return False
    if not str(card["license_url"]).startswith("https://"):
        return False
    path = card_path(card, root=root)
    if not path.is_file() or path.stat().st_size > 2_000_000:
        return False
    return hashlib.sha256(path.read_bytes()).hexdigest() == card["sha256"]


def load_cards(path: Path = CATALOG, *, root: Path = ROOT,
               minimum_per_category: int = 60, strict: bool = True) -> tuple[dict, ...]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    cards = []
    ids = set()
    for row in payload["cards"]:
        card = dict(row)
        if card.get("id") in ids or not _valid(card, root=Path(root)):
            if strict:
                raise ValueError("identity_catalog_invalid")
            continue
        ids.add(card["id"])
        cards.append(card)
    for category in ("profession", "celebrity"):
        if sum(card["category"] == category for card in cards) < minimum_per_category:
            raise ValueError("identity_catalog_too_small")
    return tuple(cards)
