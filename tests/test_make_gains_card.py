import xml.etree.ElementTree as ET

from conftest import inventory, skill, score_ev

NS = "{http://www.w3.org/2000/svg}"
GREEN, RED, GREY = "#1a7f37", "#cf222e", "#59636e"


def build(repo, *skills, args=(), public=("technical", "mental")):
    repo.write_skills(inventory(*skills, public=public))
    out = repo.run("make_gains_card.py", *args)
    root = ET.fromstring((repo.path / "widget" / "gains-card.svg").read_text())
    return out.stdout.strip(), root


def arrows(root):
    return [t.get("fill") for t in root.iter(NS + "text") if t.text == "→"]


def texts(root):
    return [t.text for t in root.iter(NS + "text")]


def test_improvement_shows_first_and_latest_score_in_green(repo):
    out, root = build(repo, skill("alpha", evidence=[
        score_ev("Kata", "2026-12-05", 70, max_score=100),
        score_ev("Kata", "2026-10-01", 40, max_score=100),
        score_ev("Kata", "2026-11-01", 55, max_score=100)]))
    assert out == "1 rows"
    t = texts(root)
    assert "40/100" in t and "70/100" in t and "55/100" not in t
    assert "Kata · 2026-10 → 2026-12" in t
    assert arrows(root) == [GREEN]


def test_drop_is_red_and_flat_is_grey(repo):
    _, root = build(repo,
                    skill("down", evidence=[score_ev("A", "2026-10-01", 9), score_ev("A", "2026-11-01", 5)]),
                    skill("flat", evidence=[score_ev("B", "2026-10-01", 5), score_ev("B", "2026-11-01", 5)]))
    assert arrows(root) == [RED, GREY]


def test_lower_is_better_from_evidence_flag(repo):
    _, root = build(repo, skill("alpha", evidence=[
        score_ev("Brier", "2026-10-01", 0.30, higher_is_better=False),
        score_ev("Brier", "2026-11-01", 0.20, higher_is_better=False)]))
    assert arrows(root) == [GREEN]


def test_lower_is_better_from_skill_test_definition(repo):
    # The quiz importer never wrote higher_is_better on evidence, so the card must fall back
    # to the skill's own test definition, or a lower Brier score shows as a red drop.
    _, root = build(repo, skill("gamma", "mental",
                                tests=[{"test_name": "Calibration quiz", "how": "x", "higher_is_better": False}],
                                evidence=[score_ev("Calibration quiz", "2026-10-01", 0.30),
                                          score_ev("Calibration quiz", "2026-11-01", 0.20)]))
    assert arrows(root) == [GREEN]


def test_ai_allowed_and_non_test_evidence_ignored(repo):
    out, root = build(repo, skill("alpha", evidence=[
        score_ev("Kata", "2026-10-01", 10, ai_allowed=True),
        {"date": "2026-10-01", "type": "commit", "provenance": "ai-directed", "note": "c"}]))
    assert out == "0 rows"
    assert "No tests logged yet." in texts(root)


def test_missing_ai_allowed_counts_as_ai(repo):
    ev = score_ev("Kata", "2026-10-01", 10)
    del ev["ai_allowed"]
    assert build(repo, skill("alpha", evidence=[ev]))[0] == "0 rows"


def test_one_row_per_test_name(repo):
    out, _ = build(repo, skill("alpha", evidence=[score_ev("A", "2026-10-01", 1), score_ev("B", "2026-10-01", 2)]))
    assert out == "2 rows"


def test_private_categories_hidden_unless_all(repo):
    s = skill("money", "financial", evidence=[score_ev("Budget", "2026-10-01", 1)])
    assert build(repo, s)[0] == "0 rows"
    assert build(repo, s, args=("--all",))[0] == "1 rows"


def test_custom_input_and_output_paths(repo):
    src = repo.write("other.json", inventory(skill("alpha", evidence=[score_ev("K", "2026-10-01", 1)])))
    repo.run("make_gains_card.py", src, repo.path / "out.svg")
    assert ET.parse(repo.path / "out.svg").getroot().tag == NS + "svg"
