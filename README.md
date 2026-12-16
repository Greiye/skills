# Skills

Evidence-backed skill levels across technical, mental, fitness and social areas, on a 1–5 rubric where a level only counts when there is dated proof. Financial skills are kept private and are never published here.

- `skills.json`: every published skill with verified level, self-estimate, evidence and test results (schema: `skills.schema.json`)
- `rubric.md`: what each level means and what evidence it needs
- `roles/`: target profile for a systems engineer role and the generated gap report
- `technical.md`, `mental.md`, `fitness.md`: plain-text inventories
- `widget/`: card builders, gap report, and importers for quiz results and GitHub commits
- `cv/`: copy of the skills CV page, live at https://greiye.github.io/skills-cv/
- `tests/`: pytest tests for every script in `widget/` plus checks on the published data (schema, no financial skills, role ids that exist). Run with `pip install -r requirements-dev.txt && python -m pytest`
- A GitHub Action rebuilds the cards and gap report on each change once the tests pass, imports commit evidence monthly, and tags a snapshot each quarter (`skills-YYYY-Qn`)
- Pull requests run the tests only; nothing is committed or pushed from a pull request

![Skills card](widget/skills-card.svg)

![Skill gains](widget/gains-card.svg)
