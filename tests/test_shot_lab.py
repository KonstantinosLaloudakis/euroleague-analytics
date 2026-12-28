"""Shot Lab's zones: the rim is Shot Quality's rim."""
import json
from pathlib import Path

import pytest

import export_dashboard_data as export

DOCS = Path(__file__).resolve().parent.parent / "docs"


def test_a_two_within_reach_of_the_basket_is_at_the_rim(tmp_path, monkeypatch):
    rows = [("2FGM", 0, 150, "B", 2), ("2FGA", -90, 90, "C", 0), ("2FGM", 0, 5, "A", 2),   # rim: 1.5 m or less
            ("2FGA", 0, 151, "B", 0), ("2FGA", 200, 100, "C", 0),                          # the rest of the paint
            ("3FGM", 0, 700, "I", 3), ("FTM", 0, 0, "A", 1), ("2FGA", "", "", "D", 0)]
    lines = ["TEAM,PLAYER,ID_ACTION,COORD_X,COORD_Y,ZONE,POINTS"] + [f"OLY,X,{a},{x},{y},{z},{p}" for a, x, y, z, p in rows]
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    Path(f"data/shot_data_{export.S}_{export.S}.csv").write_text("\n".join(lines), encoding="utf-8")
    zones = export.build_shot_stats()["league"]
    assert {z: (v["attempts"], v["makes"]) for z, v in zones.items()} == {"A": (3, 2), "B": (1, 0), "C": (1, 0), "D": (1, 0), "I": (1, 1)}


def test_the_published_rim_share_is_shot_qualitys():
    """Shot Quality's file may be a round apart, so the two shares only have to be close."""
    from season_config import CURRENT_SEASON
    quality = DOCS / "data" / "shots" / f"{CURRENT_SEASON}.json"
    if not quality.exists():
        pytest.skip("no shots this season yet")
    zones = json.loads((DOCS / "data" / "current" / "shot_stats.json").read_text(encoding="utf-8"))["league"]
    share = zones["A"]["attempts"] / sum(z["attempts"] for z in zones.values())
    assert share == pytest.approx(json.loads(quality.read_text(encoding="utf-8"))["league"]["rim_share"], abs=0.02)
