<p align="center">
  <img src="assets/banner.png" alt="begging-for-recommenders" width="100%">
</p>

<h2 align="center">begging-for-recommenders</h2>

<p align="center">
NIW / EB-1A green card toolkit — find the people who already know your work, and ask them.
</p>

<p align="center">
The hardest part of your petition isn't writing. It's finding 5 strangers willing to vouch for you.<br>
Except they're not strangers. They cited your paper. They forked your repo. They built on your patent.<br>
You just haven't found them yet.
</p>

<p align="center">
<a href="#"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License"></a>
&nbsp;
<a href="#"><img src="https://img.shields.io/badge/works%20for-NIW%20%7C%20EB--1A-green" alt="NIW EB-1A"></a>
</p>

---

## 🧠 What this is

Most applicants find recommenders the same way:

> Open Scholar → scroll citation list → Google the name → guess the email → cold email a stranger → get ignored → repeat

A researcher with 200 citations does this 200 times, lands 4 responses, gets 2 yes.

**This tool turns that into a 10-minute scan.**

It finds everyone who has already engaged with your work — paper citations, GitHub forks, patent references — scores them by how credible they'd look to USCIS, and outputs a ranked list with a tracker.

The people most likely to say yes have **already said yes** — in a citation, a star, a patent number. You just haven't looked.

---

## 👤 Who this is for

| You are... | You have... | Path |
|---|---|---|
| Researcher / academic | Google Scholar URL | `fetch_profile.py --scholar-url` |
| Researcher (no Scholar) | Your name or paper DOIs | `fetch_profile.py --name` or `--dois` |
| Software engineer / OSS dev | GitHub repos with stars | `fetch_github_citations.py` |
| Engineer / inventor | US patent numbers | `fetch_patent_citations.py` |
| Mixed | Papers + code + patents | Run any combination |

No Scholar profile? No problem. GitHub-only or patent-only paths are fully standalone.

---

## ⚡ Quickstart

```bash
pip install pyalex scholarly requests
```

**Academic (Google Scholar)**
```bash
python scripts/fetch_profile.py --scholar-url "https://scholar.google.com/citations?user=XXXX"
python scripts/fetch_citations.py --profile data/profiles/<id>.json
python scripts/score_candidates.py --citations data/profiles/<id>_citations.json
```

**Open source developer (GitHub)**
```bash
# optional: set GITHUB_TOKEN for higher rate limits
python scripts/fetch_github_citations.py --github-user yourname --author-name "Your Name"
```

**Inventor (patents)**
```bash
python scripts/fetch_patent_citations.py --patents "US10234567,US9876543" --author-name "Your Name"
```

Output lands in `data/output/` — a markdown tracker, one entry per candidate, ready to work through.

---

## 📋 What the output looks like

```markdown
## 1. Dr. Jane Doe  (Score: 72)
**Institution:** MIT CSAIL
**h-index:** 18   **Cited your work:** 2x   **Last cite:** 2023
**Paper:** _Scalable urban mapping via multiview learning..._
- [ ] Contacted  - [ ] Replied  - [ ] Agreed
```

One file. Work through it top to bottom. Check boxes as you go.

---

## ⚖️ How it differs from doing it manually

| Manual | This |
|---|---|
| Open Scholar, scroll 200 names | Automated scan across papers, GitHub, patents |
| No signal on who to prioritize | Scored by company tier, h-index, recency, engagement depth |
| Miss GitHub-only developers entirely | GitHub path: contributors > issue authors > stargazers |
| Miss patent inventors entirely | Patent path: Google Patents forward citations, no API key needed |
| Spreadsheet you built by hand | Tracker with checkboxes, generated automatically |

---

## 🏆 Scoring

Scores reflect **USCIS credibility**, not just academic prestige.

**Academic**
- h-index, institution, recency, how many of your papers they cited

**GitHub**
- PR contributor (30 pts) > issue author (20) > stargazer (10)
- Plus: TIER1 company (Google, Meta, OpenAI…) adds 30 pts, follower count adds up to 25

**Patents**
- Assignee company tier (TIER1 = 30 pts, any company = 10–20)
- Inventor patent count, recency, cited multiple of your patents

---

## 📦 Install & run

```bash
git clone https://github.com/Jasper0122/begging-for-niw-eb1a-recommenders.git
cd begging-for-niw-eb1a-recommenders
pip install pyalex scholarly requests
```

No API keys required. Optional: `GITHUB_TOKEN` env var for higher GitHub rate limits.

---

## 🤔 Why not just use ChatGPT / Google?

ChatGPT can't tell you who cited your specific paper. Google can — but you'd have to do it 8 papers × 100 citations × manual filtering yourself.

This tool queries OpenAlex (30M+ papers), GitHub's API, and Google Patents — and scores the results against USCIS credibility criteria automatically.

---

## 🗂️ Structure

```
scripts/
  fetch_profile.py          get your papers (Scholar / OpenAlex / manual DOIs)
  fetch_citations.py        OpenAlex → who cited each paper
  score_candidates.py       rank academic citers
  fetch_github_citations.py GitHub engagement → ranked candidates
  fetch_patent_citations.py Google Patents forward citations → ranked candidates

data/
  profiles/   raw API cache (gitignored)
  output/     your tracker files (gitignored)
```

---

## ⚠️ Known limits

- **Email finding**: outputs name + institution — finding the actual email is still manual (faculty page, Scholar, LinkedIn)
- **Co-author check**: name-match only, does not query full co-authorship graph yet
- **Google Scholar**: `scholarly` breaks when Google blocks scrapers — run off-peak or use a VPN

---

*Your recommenders are out there. They already cited you.*
*This just helps you find them before you run out of time.*
