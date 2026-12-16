"""The importer is run against a fake `gh` CLI on PATH that serves canned API pages,
so these tests never touch the network."""
import json
import os
import stat
import sys

import pytest

from conftest import inventory, skill

FAKE_GH = """#!{python}
import json, os, sys, urllib.parse
path = sys.argv[2]
with open(os.environ["FAKE_GH_LOG"], "a") as f:
    f.write(path + "\\n")
repo = path.split("/commits")[0][len("repos/"):]
page = int(urllib.parse.parse_qs(urllib.parse.urlparse(path).query).get("page", ["1"])[0])
data = json.load(open(os.environ["FAKE_GH_DATA"]))
if repo not in data:
    sys.stderr.write("HTTP 404: Not Found")
    sys.exit(1)
pages = data[repo]
print(json.dumps(pages[page - 1] if page <= len(pages) else []))
"""


def commit(date, login="Greiye", name="Mike", msg="work"):
    return {"author": {"login": login} if login else None, "committer": {"login": "web-flow"},
            "commit": {"author": {"name": name, "date": date}, "message": msg}}


def claude(date):
    return commit(date, login=None, name="Claude", msg="fix\n\nCo-Authored-By: Claude <noreply@anthropic.com>")


@pytest.fixture
def gh(repo, tmp_path_factory):
    bin_dir = tmp_path_factory.mktemp("bin")
    exe = bin_dir / "gh"
    exe.write_text(FAKE_GH.format(python=sys.executable))
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    log, data = bin_dir / "calls.log", bin_dir / "data.json"
    log.write_text("")

    def run(pages_by_repo, rmap, *args):
        data.write_text(json.dumps(pages_by_repo))
        repo.write("widget/repo-map.json", {"_note": "n", **rmap})
        env = {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "FAKE_GH_LOG": str(log), "FAKE_GH_DATA": str(data)}
        out = repo.run("import_github_commits.py", "--since", "2026-10-01", *args, env=env)
        return out.stdout, log.read_text().split()

    repo.write_skills(inventory(skill("a"), skill("b"), skill("c")))
    return run


def test_one_evidence_entry_per_repo_month_and_skill(repo, gh):
    out, calls = gh({"Greiye/x": [[commit("2026-11-02T10:00:00Z"), commit("2026-11-20T10:00:00Z"),
                                   commit("2026-12-01T10:00:00Z")]]},
                    {"Greiye/x": ["a", "b"]})
    assert "added 4, updated 0" in out
    assert calls == ["repos/Greiye/x/commits?since=2026-10-01T00:00:00Z&per_page=100&page=1"]
    ev = repo.by_id()["a"]["evidence"]
    assert [e["source_key"] for e in ev] == ["github:Greiye/x:2026-11", "github:Greiye/x:2026-12"]
    nov = ev[0]
    assert nov["date"] == "2026-11-20" and nov["type"] == "commit" and nov["provenance"] == "self-reported"
    assert nov["note"] == "2 commits (0 with Claude) in Greiye/x, 2026-11"
    assert nov["link"] == "https://github.com/Greiye/x/commits?author=Greiye"
    assert repo.by_id()["b"]["evidence"] == ev
    assert repo.by_id()["c"]["evidence"] == []


def test_other_peoples_commits_are_ignored(repo, gh):
    out, _ = gh({"Greiye/x": [[commit("2026-11-02T10:00:00Z", login="someone", name="Someone"),
                              commit("2026-11-03T10:00:00Z", login="GREIYE")]]}, {"Greiye/x": ["a"]})
    assert repo.by_id()["a"]["evidence"][0]["note"].startswith("1 commits")


def test_claude_majority_is_ai_directed(repo, gh):
    gh({"Greiye/x": [[claude("2026-11-01T00:00:00Z"), commit("2026-11-02T00:00:00Z"),
                      claude("2026-12-01T00:00:00Z"), commit("2026-12-02T00:00:00Z"), commit("2026-12-03T00:00:00Z")]]},
       {"Greiye/x": ["a"]})
    nov, dec = repo.by_id()["a"]["evidence"]
    assert nov["provenance"] == "ai-directed"  # a tie counts as AI-directed
    assert nov["note"] == "2 commits (1 with Claude) in Greiye/x, 2026-11"
    assert dec["provenance"] == "self-reported"


def test_rerun_updates_instead_of_duplicating(repo, gh):
    gh({"Greiye/x": [[commit("2026-11-02T10:00:00Z")]]}, {"Greiye/x": ["a"]})
    out, _ = gh({"Greiye/x": [[commit("2026-11-02T10:00:00Z"), commit("2026-11-09T10:00:00Z")]]}, {"Greiye/x": ["a"]})
    assert "added 0, updated 1" in out
    ev = repo.by_id()["a"]["evidence"]
    assert len(ev) == 1 and ev[0]["note"].startswith("2 commits") and ev[0]["date"] == "2026-11-09"


def test_existing_hand_written_evidence_is_kept(repo, gh):
    data = repo.skills()
    data["skills"][0]["evidence"] = [{"date": "2026-01-01", "type": "doc", "provenance": "hand-built", "note": "keep"}]
    repo.write_skills(data)
    gh({"Greiye/x": [[commit("2026-11-02T10:00:00Z")]]}, {"Greiye/x": ["a"]})
    assert [e["note"] for e in repo.by_id()["a"]["evidence"]][0] == "keep"


def test_follows_pages_until_a_short_page(repo, gh):
    full = [commit(f"2026-11-{d:02d}T00:00:00Z") for d in range(1, 29) for _ in range(4)][:100]
    out, calls = gh({"Greiye/x": [full, [commit("2026-12-01T00:00:00Z")]]}, {"Greiye/x": ["a"]})
    assert [c.rsplit("=", 1)[1] for c in calls] == ["1", "2"]
    notes = [e["note"] for e in repo.by_id()["a"]["evidence"]]
    assert notes == ["100 commits (0 with Claude) in Greiye/x, 2026-11", "1 commits (0 with Claude) in Greiye/x, 2026-12"]


def test_failing_repo_is_reported_and_others_still_import(repo, gh):
    out, _ = gh({"Greiye/ok": [[commit("2026-11-02T10:00:00Z")]]}, {"Greiye/gone": ["a"], "Greiye/ok": ["b"]})
    assert "! Greiye/gone: CalledProcessError" in out
    assert repo.by_id()["a"]["evidence"] == [] and len(repo.by_id()["b"]["evidence"]) == 1


def test_unknown_skill_ids_and_note_keys_are_skipped(repo, gh):
    out, calls = gh({"Greiye/x": [[commit("2026-11-02T10:00:00Z")]]}, {"Greiye/x": ["nope", "a"]})
    assert "added 1" in out and len(calls) == 1  # the _note key is not fetched as a repo


def test_dry_run_leaves_file_alone(repo, gh):
    before = repo.skills_file.read_text()
    out, _ = gh({"Greiye/x": [[commit("2026-11-02T10:00:00Z")]]}, {"Greiye/x": ["a"]}, "--dry-run")
    assert "added 1" in out and repo.skills_file.read_text() == before


def test_custom_author(repo, gh):
    gh({"Greiye/x": [[commit("2026-11-02T10:00:00Z", login="pal")]]}, {"Greiye/x": ["a"]}, "--author", "pal")
    assert repo.by_id()["a"]["evidence"][0]["link"].endswith("?author=pal")
