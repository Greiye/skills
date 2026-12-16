"""Shared helpers. Each widget script is copied into a temp repo layout and run as a
subprocess, exactly as the GitHub Action runs it, so nothing here touches the real data."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WIDGET = ROOT / "widget"


def skill(id, category="technical", level=None, claimed=None, status="active", evidence=None, tests=None, **extra):
    s = {"id": id, "skill": extra.pop("name", id.title()), "category": category, "level": level,
         "claimed_level": claimed, "estimate_1_10": None, "status": status,
         "evidence": evidence or [], "history": [{"month": "2026-11", "level": level, "claimed_level": claimed}]}
    if tests is not None:
        s["tests"] = tests
    s.update(extra)
    return s


def score_ev(name, date, score, ai_allowed=False, **extra):
    return {"date": date, "type": "test", "provenance": "self-reported", "note": "t",
            "test_name": name, "score": score, "ai_allowed": ai_allowed, **extra}


def inventory(*skills, public=("technical", "mental")):
    return {"version": 1, "updated": "2026-12-01", "scale": "rubric.md",
            "visibility": {"public": list(public), "private": ["financial"]}, "skills": list(skills)}


class Repo:
    """A throwaway copy of the repo layout: <tmp>/skills.json, <tmp>/widget/*.py, <tmp>/roles/."""

    def __init__(self, path: Path):
        self.path = path
        (path / "widget").mkdir()
        (path / "roles").mkdir()
        for f in WIDGET.glob("*.py"):
            shutil.copy(f, path / "widget" / f.name)

    @property
    def skills_file(self):
        return self.path / "skills.json"

    def write_skills(self, data):
        self.skills_file.write_text(json.dumps(data, indent=1, ensure_ascii=False))

    def skills(self):
        return json.loads(self.skills_file.read_text())

    def by_id(self):
        return {s["id"]: s for s in self.skills()["skills"]}

    def write(self, rel, data):
        p = self.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data if isinstance(data, str) else json.dumps(data))
        return p

    def run(self, script, *args, env=None, check=True):
        e = {k: v for k, v in os.environ.items() if k != "GITHUB_TOKEN"}
        e.update(env or {})
        r = subprocess.run([sys.executable, "-I", str(self.path / "widget" / script), *map(str, args)],
                           cwd=self.path, env=e, capture_output=True, text=True, timeout=60)
        if check and r.returncode != 0:
            raise AssertionError(f"{script} exited {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}")
        return r


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)
