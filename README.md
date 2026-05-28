# begging-for-recommenders

> Stop cold-emailing strangers. Find the people who already know your work — and ask them.

A CLI toolkit that automates the hardest part of NIW / EB-1A green card applications: finding **independent recommenders** who can write credible letters of support.

---

## The problem

USCIS expects 5–8 recommendation letters, with at least 3–4 from people who:
- Know your work **by reputation**, not personal relationship
- Have **never co-authored** with you
- Hold **senior positions** in your field

Most applicants do this by hand: scrolling through Google Scholar citation lists one by one, Googling names, guessing at emails. It takes weeks and the hit rate is low.

This tool finds them automatically — across papers, GitHub repos, and patents.

---

## Who this is for

| You are... | Input you have | Path to use |
|---|---|---|
| Academic / researcher | Google Scholar profile URL | Path A |
| Academic (no Scholar) | Your name or paper DOIs | Path B / C |
| Software engineer / OSS dev | GitHub username | Path D |
| Engineer / inventor | US patent numbers | Path E |
| Mixed (papers + code) | Any combination | Paths A–E combined |

---

## Quickstart

```bash
pip install pyalex scholarly requests
```

### Path A — Academic (Google Scholar)
```bash
python scripts/fetch_profile.py --scholar-url "https://scholar.google.com/citations?user=XXXX"
python scripts/fetch_citations.py --profile data/profiles/<id>.json
python scripts/score_candidates.py --citations data/profiles/<id>_citations.json
```

### Path B — Academic (no Scholar, search by name)
```bash
python scripts/fetch_profile.py --name "Jane Smith"
python scripts/fetch_citations.py --profile data/profiles/<id>.json
python scripts/score_candidates.py --citations data/profiles/<id>_citations.json
```

### Path C — Academic (manual DOI list)
```bash
python scripts/fetch_profile.py --dois "10.1234/abc,10.5678/def" --author-name "Jane Smith"
python scripts/fetch_citations.py --profile data/profiles/<id>.json
python scripts/score_candidates.py --citations data/profiles/<id>_citations.json
```

### Path D — GitHub / open source (no papers needed)
```bash
# Optional but recommended: set GITHUB_TOKEN for higher rate limits
# $env:GITHUB_TOKEN = "your_token"
python scripts/fetch_github_citations.py --github-user yourname --author-name "Jane Smith"
```
Finds: contributors who submitted PRs, issue authors, stargazers — then scores by company tier and follower count.

### Path E — Patents (no papers needed)
```bash
python scripts/fetch_patent_citations.py --patents "US10234567,US9876543" --author-name "Jane Smith"
```
Finds: inventors of patents that cited your patents, ranked by company tier and patent count. No API key needed — scrapes Google Patents.

---

## Output

Each path generates two files in `data/output/`:

```
{id}_candidates.md      ← ranked candidate list (academic)
{id}_github_tracker.md  ← ranked candidate list (GitHub)
{id}_patents_tracker.md ← ranked candidate list (patents)
```

Each candidate entry looks like:
```markdown
## 1. Dr. Jane Doe  (Score: 72)
**Institution:** MIT CSAIL
**h-index:** 18
**Cited your work:** 2x   **Last cite:** 2023
**Paper:** _Deep learning approaches to urban mapping..._
- [ ] Contacted  - [ ] Replied  - [ ] Agreed
```

---

## Scoring

### Academic candidates (`score_candidates.py`)

| Factor | Points | Why |
|--------|--------|-----|
| h-index × 2 (cap 30) | 0–30 | Seniority |
| Has institution | 10 | Filters noise |
| Cited ≥ 2020 | 15 | Currently active in your area |
| Cited 2017–2019 | 8 | Still relevant |
| Works count / 10 (cap 10) | 0–10 | Productivity |
| Cited ≥ 2 of your papers | +10 | Stronger signal |

### GitHub candidates

| Factor | Points | Why |
|--------|--------|-----|
| Contributor (PR/commit) | 30 | Deepest engagement |
| Issue author | 20 | Real usage |
| Stargazer | 10 | Baseline interest |
| Followers / 20 (cap 25) | 0–25 | Developer reputation |
| TIER1 company (Google, Meta…) | 30 | USCIS credibility |
| University / research | 20 | Credibility |
| Used ≥ 2 of your repos | +10 | Stronger signal |

### Patent candidates

| Factor | Points | Why |
|--------|--------|-----|
| TIER1 company assignee | 30 | USCIS credibility |
| Any company assignee | 10–20 | Better than individual |
| Inventor patent count / 3 (cap 20) | 0–20 | Prolific = credible |
| Cited ≥ 2022 | 15 | Recent adoption |
| Cited ≥ 2019 | 8 | Still recent |
| Cited ≥ 2 of your patents | +15 | Overlapping research |

---

## Architecture

```
scripts/
  fetch_profile.py          Step 1: get your papers (Scholar / OpenAlex / DOIs)
  fetch_citations.py        Step 2: OpenAlex → who cited each paper
  score_candidates.py       Step 3: rank academic citers
  fetch_github_citations.py Steps 2+3: GitHub engagement → ranked candidates
  fetch_patent_citations.py Steps 2+3: Google Patents forward citations → ranked candidates

data/
  profiles/     raw API data (JSON, gitignored)
  output/       tracker markdown files (gitignored)

.claude/commands/
  niw-recommender.md        Claude skill for interactive guided flow
```

---

## Claude Skill (optional)

If you use [Claude Code](https://claude.ai/code), there's a `/niw-recommender` skill in `.claude/commands/` that:

1. Asks which paths you have (Scholar / GitHub / patents)
2. Runs the right scripts for you
3. Presents ranked candidates with context
4. Drafts personalized cold emails for each one
5. Generates a tracker checklist

---

## Known limitations

- **Co-author independence**: checks name match only — does not query OpenAlex co-authorship graph yet
- **Email finding**: outputs name + institution; finding the actual email is still manual (faculty page, Scholar profile, LinkedIn)
- **Google Scholar fragility**: `scholarly` breaks when Google blocks scrapers; run during off-hours or use a VPN
- **Google Patents rate limits**: adds `time.sleep()` between requests; large patent portfolios will take a few minutes

---

## Dependencies

```
pyalex>=0.21      # OpenAlex API (academic path)
scholarly>=1.7    # Google Scholar scraper (optional, Path A only)
requests          # Google Patents + GitHub API
```

No API keys required for OpenAlex, Google Patents, or public GitHub repos.
Optional: `GITHUB_TOKEN` env var for higher GitHub rate limits (60 → 5000 req/hr).
