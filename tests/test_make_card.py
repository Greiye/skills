import xml.etree.ElementTree as ET

from conftest import inventory, skill

NS = "{http://www.w3.org/2000/svg}"


def build(repo, *skills, **kw):
    repo.write_skills(inventory(*skills, **kw))
    out = repo.run("make_card.py")
    svg = (repo.path / "widget" / "skills-card.svg").read_text()
    return out.stdout, svg, ET.fromstring(svg)


def labels(root):
    return [t.text for t in root.iter(NS + "text")][2:-1]  # skip title, subtitle and footer


def test_card_is_valid_svg_with_public_rows_only(repo):
    out, svg, root = build(repo,
                           skill("alpha", level=3, claimed=4),
                           skill("gamma", "mental", level=1),
                           skill("money", "financial", level=5),
                           skill("body", "fitness", level=2))
    assert out.strip() == "2 rows"
    assert root.tag == NS + "svg"
    assert labels(root) == ["Alpha", "Gamma"]
    assert "Money" not in svg and "Body" not in svg


def test_per_skill_public_flag_overrides_private_category(repo):
    _, _, root = build(repo, skill("body", "fitness", level=2, public=True))
    assert labels(root) == ["Body"]


def test_planned_skills_are_left_off(repo):
    _, _, root = build(repo, skill("alpha", level=1), skill("later", status="planned"))
    assert labels(root) == ["Alpha"]


def test_rows_sorted_by_verified_level_unrated_last(repo):
    _, _, root = build(repo, skill("low", level=1), skill("none"), skill("high", level=4))
    assert labels(root) == ["High", "Low", "None"]


def test_segments_show_level_then_self_estimate(repo):
    _, _, root = build(repo, skill("alpha", level=2, claimed=4))
    rects = [r for r in root.iter(NS + "rect")][1:]  # first rect is the background
    assert len(rects) == 5
    solid = [r for r in rects if r.get("fill") == "#2a78d6"]
    outline = [r for r in rects if r.get("fill") == "none" and r.get("stroke") == "#2a78d6"]
    empty = [r for r in rects if r.get("class") == "e"]
    assert (len(solid), len(outline), len(empty)) == (2, 2, 1)


def test_claimed_below_verified_does_not_add_outline(repo):
    _, _, root = build(repo, skill("alpha", level=3, claimed=1))
    rects = list(root.iter(NS + "rect"))[1:]
    assert sum(r.get("fill") == "#2a78d6" for r in rects) == 3
    assert sum(r.get("class") == "e" for r in rects) == 2


def test_long_names_truncated_and_markup_escaped(repo):
    long = "Very long skill name that keeps going & going past forty chars"
    _, svg, root = build(repo, skill("alpha", level=1, name=long), skill("beta", level=1, name="<b>Tags</b>"))
    texts = labels(root)
    assert texts[0] == long[:39] + "…" and len(texts[0]) == 40
    assert texts[1] == "<b>Tags</b>"
    assert "<b>" not in svg  # escaped in the file


def test_height_grows_with_rows_and_footer_has_date(repo):
    _, _, one = build(repo, skill("a", level=1))
    _, _, three = build(repo, skill("a", level=1), skill("b", level=1), skill("c", level=1))
    assert int(three.get("height")) - int(one.get("height")) == 2 * 22
    assert "Updated 2026-12-01" in list(three.iter(NS + "text"))[-1].text


def test_defaults_to_technical_when_visibility_missing(repo):
    data = inventory(skill("alpha", level=1), skill("gamma", "mental", level=1))
    del data["visibility"]
    repo.write_skills(data)
    assert repo.run("make_card.py").stdout.strip() == "1 rows"
