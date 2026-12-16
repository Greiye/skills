"""Import quiz-app results into skills.json as type=test evidence.
Usage: python import_quiz_results.py results.csv|results.json [--map quiz-map.json] [--dry-run]
Each result needs: date, quiz (test name), score. Optional: max_score, ai_allowed (default false),
timed_minutes, skill_id, link. If skill_id is missing, quiz-map.json maps quiz name -> skill id.
Re-running is safe: a result with the same skill, test, date and score is skipped."""
import csv, json, sys, pathlib, argparse
here = pathlib.Path(__file__).parent
ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("--map"); ap.add_argument("--skills", default=str(here.parent / "skills.json")); ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
src = pathlib.Path(a.src)
rows = json.loads(src.read_text()) if src.suffix == ".json" else list(csv.DictReader(src.open(newline="")))
if isinstance(rows, dict) and rows.get("app") == "MikeStudyApp":  # native export from the study app
    rows = [{"date": r["endISO"], "quiz": r.get("focusLabel") or r.get("courseName") or r["course"], "course": r["course"],
             "score": r["pct"], "max_score": 100, "ai_allowed": r.get("aiAllowed", False),
             "timed_minutes": round(r["durationSec"] / 60, 1)} for r in rows["results"]]
qmap = json.loads(pathlib.Path(a.map).read_text()) if a.map else {}
d = json.loads(pathlib.Path(a.skills).read_text()); by_id = {s["id"]: s for s in d["skills"]}
truthy = lambda v: str(v).strip().lower() in ("1", "true", "yes", "y")
added = skipped = 0; problems = []
for r in rows:
    sid = (r.get("skill_id") or qmap.get(r.get("quiz", "")) or qmap.get(r.get("course", ""), "") or "").strip()
    if sid not in by_id: problems.append(f"no skill for quiz {r.get('quiz')!r}"); continue
    e = {"date": str(r["date"])[:10], "type": "test", "provenance": "self-reported" if not r.get("link") else "third-party",
         "test_name": r["quiz"], "score": float(r["score"]), "ai_allowed": truthy(r.get("ai_allowed", False)),
         "note": f"Quiz app result: {r['quiz']}"}
    if r.get("max_score"): e["max_score"] = float(r["max_score"])
    if r.get("timed_minutes"): e["timed_minutes"] = float(r["timed_minutes"])
    if r.get("link"): e["link"] = r["link"]
    s = by_id[sid]
    hib = next((t.get("higher_is_better", True) for t in s.get("tests", []) if t.get("test_name") == e["test_name"]), True)
    if not hib: e["higher_is_better"] = False
    if any(x.get("type") == "test" and x.get("test_name") == e["test_name"] and x["date"] == e["date"] and x.get("score") == e["score"] for x in s["evidence"]):
        skipped += 1; continue
    s["evidence"].append(e); added += 1
    m = e["date"][:7]; h = next((x for x in s["history"] if x["month"] == m), None)
    if h is None: h = {"month": m, "level": s["level"], "claimed_level": s["claimed_level"]}; s["history"].append(h); s["history"].sort(key=lambda x: x["month"])
    if not e["ai_allowed"]:  # best score this month; "best" is the lowest when lower is better
        cur = h.get("test_score")
        h["test_score"] = e["score"] if cur is None else (max if hib else min)(cur, e["score"])
print(f"added {added}, skipped {skipped} duplicates"); [print("!", p) for p in problems]
if not a.dry_run: pathlib.Path(a.skills).write_text(json.dumps(d, indent=1, ensure_ascii=False))
