import hashlib
import json

import pytest

from src.features.identity_catalog import load_cards
from src.features.identity_catalog import CATALOG


def test_catalog_rejects_missing_hash_and_secret_alias_clues(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    photo = assets / "farmer.jpg"
    photo.write_bytes(b"fixture-image")
    row = {"id": "job_farmer", "category": "profession", "name": "Çiftçi",
           "aliases": ["ciftci"], "clues": ["Toprak", "Ekin", "Mevsim", "Tarla", "Tırpan"],
           "image": "assets/farmer.jpg", "sha256": hashlib.sha256(photo.read_bytes()).hexdigest(),
           "source_url": "https://commons.wikimedia.org/wiki/File:Farmer.jpg",
           "author": "Example", "license": "CC BY 4.0",
           "license_url": "https://creativecommons.org/licenses/by/4.0/"}
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"cards": [row]}), encoding="utf-8")
    assert load_cards(path, root=tmp_path, minimum_per_category=0)[0]["id"] == "job_farmer"
    row["sha256"] = "0" * 64
    path.write_text(json.dumps({"cards": [row]}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_cards(path, root=tmp_path, minimum_per_category=0)
    assert load_cards(path, root=tmp_path, minimum_per_category=0, strict=False) == ()
    row["sha256"] = hashlib.sha256(photo.read_bytes()).hexdigest()
    row["author"] = "Wikimedia Commons contributor"
    path.write_text(json.dumps({"cards": [row]}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_cards(path, root=tmp_path, minimum_per_category=0)


def test_shipping_catalog_has_sixty_verified_cards_per_category():
    cards = load_cards()
    assert sum(card["category"] == "profession" for card in cards) >= 60
    assert sum(card["category"] == "celebrity" for card in cards) >= 60


def test_attribution_table_has_one_complete_row_per_card():
    lines = (CATALOG.parent / "ATTRIBUTION.md").read_text(encoding="utf-8").splitlines()
    table = [line for line in lines if line.startswith("|")]
    assert len(table) == len(load_cards()) + 2
    assert all(line.count("|") == 5 for line in table)
