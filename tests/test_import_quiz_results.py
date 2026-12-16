import csv
import json

from conftest import inventory, skill

FIELDS = ["date", "quiz", "score", "max_score", "ai_allowed", "timed_minutes", "skill_id", "link"]


def setup(repo, *extra):
    repo.write_skills(inventory(
        skill("python", level=1, claimed=2),
        skill("calib", "mental", tests=[{"test_name": "Calibration quiz", "how": "x", "higher_is_better": False}]),
        *extra))
    repo.write("widget/quiz-map.json", {"_note": "n", "D335": "python", "Calibration quiz": "calib"})


def write_csv(repo, rows, name="results.csv"):
    p = repo.path / name
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return p


def run(repo, src, *args):
    return repo.run("import_quiz_results.py", src, "--map", repo.path / "widget" / "quiz-map.json", *args)


def test_csv_row_becomes_test_evidence_and_history(repo):
    setup(repo)
    src = write_csv(repo, [{"date": "2026-12-03T10:00:00", "quiz": "D335", "score": "72", "max_score": "100",
                            "ai_allowed": "no", "timed_minutes": "30"}])
    out = run(repo, src)
    assert "added 1, skipped 0" in out.stdout
    s = repo.by_id()["python"]
    assert s["evidence"] == [{"date": "2026-12-03", "type": "test", "provenance": "self-reported", "test_name": "D335",
                              "score": 72.0, "ai_allowed": False, "note": "Quiz app result: D335",
                              "max_score": 100.0, "timed_minutes": 30.0}]
    assert s["history"][-1] == {"month": "2026-12", "level": 1, "claimed_level": 2, "test_score": 72.0}


def test_rerun_skips_duplicates(repo):
    setup(repo)
    src = write_csv(repo, [{"date": "2026-12-03", "quiz": "D335", "score": "72"}])
    run(repo, src)
    out = run(repo, src)
    assert "added 0, skipped 1 duplicates" in out.stdout
    assert len(repo.by_id()["python"]["evidence"]) == 1


def test_dry_run_writes_nothing(repo):
    setup(repo)
    before = repo.skills_file.read_text()
    out = run(repo, write_csv(repo, [{"date": "2026-12-03", "quiz": "D335", "score": "72"}]), "--dry-run")
    assert "added 1" in out.stdout
    assert repo.skills_file.read_text() == before


def test_unmapped_quiz_reported_not_imported(repo):
    setup(repo)
    out = run(repo, write_csv(repo, [{"date": "2026-12-03", "quiz": "Mystery", "score": "1"}]))
    assert "! no skill for quiz 'Mystery'" in out.stdout
    assert all(not s["evidence"] for s in repo.skills()["skills"])


def test_explicit_skill_id_beats_map(repo):
    setup(repo, skill("other"))
    run(repo, write_csv(repo, [{"date": "2026-12-03", "quiz": "D335", "score": "5", "skill_id": "other"}]))
    assert len(repo.by_id()["other"]["evidence"]) == 1 and not repo.by_id()["python"]["evidence"]


def test_ai_allowed_result_does_not_set_history_score(repo):
    setup(repo)
    run(repo, write_csv(repo, [{"date": "2026-12-03", "quiz": "D335", "score": "90", "ai_allowed": "Yes"}]))
    s = repo.by_id()["python"]
    assert s["evidence"][0]["ai_allowed"] is True
    assert "test_score" not in s["history"][-1]


def test_month_keeps_best_score_and_history_stays_sorted(repo):
    setup(repo)
    run(repo, write_csv(repo, [{"date": "2026-12-01", "quiz": "D335", "score": "60"},
                               {"date": "2026-12-09", "quiz": "D335", "score": "80"},
                               {"date": "2026-12-20", "quiz": "D335", "score": "70"},
                               {"date": "2026-10-02", "quiz": "D335", "score": "40"}]))
    h = repo.by_id()["python"]["history"]
    assert [x["month"] for x in h] == ["2026-10", "2026-11", "2026-12"]
    assert h[-1]["test_score"] == 80.0 and h[0]["test_score"] == 40.0


def test_zero_score_is_a_real_score(repo):
    setup(repo)
    run(repo, write_csv(repo, [{"date": "2026-12-01", "quiz": "D335", "score": "0"},
                               {"date": "2026-12-02", "quiz": "D335", "score": "0"}]))
    assert repo.by_id()["python"]["history"][-1]["test_score"] == 0.0


def test_lower_is_better_test_keeps_lowest_score(repo):
    # Brier score: 0.18 is the best result of the month, not 0.30.
    setup(repo)
    run(repo, write_csv(repo, [{"date": "2026-12-01", "quiz": "Calibration quiz", "score": "0.30"},
                               {"date": "2026-12-08", "quiz": "Calibration quiz", "score": "0.18"},
                               {"date": "2026-12-15", "quiz": "Calibration quiz", "score": "0.25"}]))
    s = repo.by_id()["calib"]
    assert s["history"][-1]["test_score"] == 0.18
    assert all(e["higher_is_better"] is False for e in s["evidence"])


def test_link_marks_third_party(repo):
    setup(repo)
    run(repo, write_csv(repo, [{"date": "2026-12-03", "quiz": "D335", "score": "1", "link": "https://example.com/r"}]))
    e = repo.by_id()["python"]["evidence"][0]
    assert e["provenance"] == "third-party" and e["link"] == "https://example.com/r"


def test_plain_json_list_input(repo):
    setup(repo)
    src = repo.write("r.json", [{"date": "2026-12-03", "quiz": "D335", "score": 50, "ai_allowed": False}])
    assert "added 1" in run(repo, src).stdout


def test_study_app_native_export(repo):
    setup(repo)
    src = repo.write("export.json", {"app": "MikeStudyApp", "results": [
        {"endISO": "2026-12-04T18:00:00Z", "course": "D335", "courseName": "Intro to Python", "pct": 85,
         "durationSec": 1230, "aiAllowed": False},
        {"endISO": "2026-12-05T18:00:00Z", "course": "D335", "focusLabel": "D335", "pct": 90, "durationSec": 60}]})
    out = run(repo, src)
    # First result's quiz name is the course name, which maps through the course code.
    assert "added 2" in out.stdout
    ev = repo.by_id()["python"]["evidence"]
    assert ev[0]["test_name"] == "Intro to Python" and ev[0]["timed_minutes"] == 20.5 and ev[0]["max_score"] == 100.0
    assert ev[1]["test_name"] == "D335" and ev[1]["ai_allowed"] is False


def test_output_is_utf8_indent_one(repo):
    setup(repo, skill("uni", name="Café ✓"))
    run(repo, write_csv(repo, [{"date": "2026-12-03", "quiz": "D335", "score": "1"}]))
    text = repo.skills_file.read_text()
    assert "Café ✓" in text and text.startswith('{\n "version"')
    json.loads(text)
