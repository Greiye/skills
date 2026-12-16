import re

from conftest import inventory, skill


def role(skills, untracked=None):
    r = {"role": "Test role", "target_date": "2027-09", "skills": skills}
    if untracked is not None:
        r["untracked"] = untracked
    return r


def run(repo, role_data, *skills):
    repo.write_skills(inventory(*skills))
    rp = repo.write("roles/test.json", role_data)
    out = repo.run("gap_report.py", rp, repo.skills_file, repo.path / "gap.md")
    return out.stdout, (repo.path / "gap.md").read_text()


def table(md):
    return [[c.strip() for c in line.strip("|").split("|")] for line in md.splitlines()
            if line.startswith("| ") and not line.startswith("| Skill")]


def test_readiness_counts_verified_levels_capped_at_target(repo):
    out, md = run(repo, role([{"id": "a", "target": 2, "why": "w"}, {"id": "b", "target": 3, "why": "w"}]),
                  skill("a", level=5), skill("b", level=1))
    # a: min(5, 2) = 2, b: 1 -> 3 of 5 = 60%
    assert "**Readiness: 60%** (3 of 5 target levels verified" in md
    assert out.strip().endswith("60 %")


def test_untracked_skills_count_as_zero_and_are_listed(repo):
    _, md = run(repo, role([{"id": "a", "target": 2, "why": "w"}], untracked=[{"skill": "Linux", "target": 2}]),
                skill("a", level=2))
    assert "**Readiness: 50%** (2 of 4" in md
    assert "## Needed but not tracked yet\n\n- Linux (target 2)" in md


def test_role_id_missing_from_skills_is_not_silently_dropped(repo):
    # A typo in the role profile used to vanish from the report and inflate readiness to 100%.
    _, md = run(repo, role([{"id": "a", "target": 2, "why": "w"}, {"id": "typo", "target": 2, "why": "w"}]),
                skill("a", level=2))
    assert "**Readiness: 50%**" in md
    assert "- typo (target 2, id not found in skills.json)" in md


def test_rows_sorted_by_biggest_gap_and_met_rows_say_met(repo):
    _, md = run(repo, role([{"id": "done", "target": 1, "why": "w1"}, {"id": "far", "target": 4, "why": "w2"},
                            {"id": "near", "target": 2, "why": "w3"}]),
                skill("done", level=3), skill("far"), skill("near", level=1))
    rows = table(md)
    assert [r[0] for r in rows] == ["Far", "Near", "Done"]
    assert rows[0][1:5] == ["0", "0", "4", "4"]
    assert rows[2][4] == "0" and rows[2][6] == "met"  # over-target gap is shown as 0


def test_next_evidence_prefers_first_suggested_test(repo):
    _, md = run(repo, role([{"id": "a", "target": 3, "why": "w"}, {"id": "b", "target": 3, "why": "w"}]),
                skill("a", level=1, tests=[{"test_name": "Kata", "how": "x"}, {"test_name": "Other", "how": "y"}]),
                skill("b", level=1))
    nxt = {r[0]: r[6] for r in table(md)}
    assert nxt == {"A": "Kata", "B": "dated proof at level 2 (see rubric)"}


def test_self_estimate_shown_and_unrated_is_zero(repo):
    _, md = run(repo, role([{"id": "a", "target": 3, "why": "Because"}]), skill("a", claimed=2))
    assert table(md) == [["A", "0", "2", "3", "3", "Because", "dated proof at level 1 (see rubric)"]]


def test_header_has_role_target_and_data_date(repo):
    _, md = run(repo, role([{"id": "a", "target": 1, "why": "w"}]), skill("a", level=1))
    assert md.startswith("# Gap report: Test role\n")
    assert "Target date 2027-09. Generated 2026-12-01" in md
    assert "Needed but not tracked yet" not in md
    assert md.endswith("\n")


def test_empty_role_does_not_divide_by_zero(repo):
    _, md = run(repo, role([]))
    assert "**Readiness: 0%** (0 of 0" in md


def test_default_output_path_sits_next_to_role(repo):
    repo.write_skills(inventory(skill("a", level=1)))
    rp = repo.write("roles/dev.json", role([{"id": "a", "target": 1, "why": "w"}]))
    repo.run("gap_report.py", rp, repo.skills_file)
    assert re.search(r"Readiness: 100%", (repo.path / "roles" / "dev-gap.md").read_text())
