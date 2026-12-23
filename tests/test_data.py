"""Checks on the real, published data. The workflow runs these before tests pass and again
after the monthly import, so a bad skills.json never reaches main."""
import datetime
import json
import re

import pytest

from conftest import ROOT, Repo

SKILLS = json.loads((ROOT / "skills.json").read_text())
SCHEMA = json.loads((ROOT / "skills.schema.json").read_text())
ROLES = {p.stem: json.loads(p.read_text()) for p in (ROOT / "roles").glob("*.json")}
IDS = {s["id"] for s in SKILLS["skills"]}


def test_matches_schema():
    jsonschema = pytest.importorskip("jsonschema")
    errors = sorted(jsonschema.Draft202012Validator(SCHEMA).iter_errors(SKILLS), key=str)
    assert not errors, "\n".join(f"{list(e.path)}: {e.message}" for e in errors[:20])


# Private forever: financial skills, and anything marked "public": false (IQ / cognitive test data).
PRIVATE_IDS = {"cognitive-ability", "fluid-reasoning", "quantitative-reasoning"}
PRIVATE_TEXT = re.compile(r"\bIQ\b|CAT-II|CognitiveMetrics|cognitive-ability|fluid-reasoning|quantitative-reasoning")


def test_private_no_financial_skills_published():
    assert not [s["id"] for s in SKILLS["skills"] if s["category"] == "financial"]
    assert "financial" not in SKILLS.get("visibility", {}).get("public", [])


def test_private_no_skill_marked_never_public():
    assert not [s["id"] for s in SKILLS["skills"] if s.get("public") is False or s["id"] in PRIVATE_IDS]


def test_private_no_iq_data_in_repo_files():
    files = [p for p in ROOT.rglob("*") if p.is_file() and p.suffix in {".json", ".md", ".svg", ".html", ".csv"}
             and ".git" not in p.parts and p.name != "skills.schema.json"]
    hits = [str(p.relative_to(ROOT)) for p in files if PRIVATE_TEXT.search(p.read_text(errors="ignore"))]
    assert not hits, f"IQ data must stay private: {hits}"


def test_ids_unique():
    ids = [s["id"] for s in SKILLS["skills"]]
    assert len(ids) == len(set(ids)), sorted(i for i in ids if ids.count(i) > 1)


def test_dates_are_real_dates():
    datetime.date.fromisoformat(SKILLS["updated"])
    for s in SKILLS["skills"]:
        for e in s["evidence"]:
            datetime.date.fromisoformat(e["date"])
        for h in s["history"]:
            assert re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", h["month"]), (s["id"], h)


def test_history_in_month_order():
    for s in SKILLS["skills"]:
        months = [h["month"] for h in s["history"]]
        assert months == sorted(months) and len(months) == len(set(months)), s["id"]


def test_verified_level_needs_evidence():
    # rubric.md: no evidence means unrated, whatever the estimate says.
    assert not [s["id"] for s in SKILLS["skills"] if s.get("level") and not s["evidence"]]


@pytest.mark.parametrize("name", sorted(ROLES))
def test_role_profiles_point_at_real_skills(name):
    r = ROLES[name]
    missing = [x["id"] for x in r["skills"] if x["id"] not in IDS]
    assert not missing, f"{name}: ids not in skills.json: {missing}"
    tracked = {s["skill"] for s in SKILLS["skills"]}
    assert not [u["skill"] for u in r.get("untracked", []) if u["skill"] in tracked]
    assert all(1 <= x["target"] <= 5 for x in r["skills"] + r.get("untracked", []))


def test_systems_engineer_core_areas_are_tracked():
    role_ids = {x["id"] for x in ROLES["systems-engineer"]["skills"]}
    assert {"linux-admin", "networking-tcpip", "scripting-automation"} <= role_ids <= IDS


@pytest.mark.parametrize("map_file", ["repo-map.json", "quiz-map.json"])
def test_import_maps_point_at_real_skills(map_file):
    m = json.loads((ROOT / "widget" / map_file).read_text())
    targets = [v for k, vs in m.items() if not k.startswith("_") for v in (vs if isinstance(vs, list) else [vs])]
    assert not [t for t in targets if t not in IDS]


def test_all_builders_run_on_real_data(tmp_path):
    repo = Repo(tmp_path)
    repo.skills_file.write_text((ROOT / "skills.json").read_text())
    role = repo.write("roles/systems-engineer.json", (ROOT / "roles" / "systems-engineer.json").read_text())
    repo.run("make_card.py")
    repo.run("make_gains_card.py")
    out = repo.run("gap_report.py", role, repo.skills_file, tmp_path / "gap.md")
    assert re.search(r"\d+ %", out.stdout)
    assert (tmp_path / "widget" / "skills-card.svg").stat().st_size > 0
