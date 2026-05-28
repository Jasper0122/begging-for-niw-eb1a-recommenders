"""
Patent path — find recommenders from patent forward citations.
For applicants with patents but few/no academic papers (industry engineers,
inventors, non-traditional backgrounds).

Data source: Google Patents (no API key needed)

Finds:
  - Patents that cited your patents (forward citations)
  - Inventors of those citing patents
  - Assignee companies

Scores by:
  - Company tier (Fortune 500 / well-known > startup > individual)
  - Inventor's patent count (prolific = more credible)
  - Recency of citing patent
  - US-based (stronger for NIW national interest argument)

Output: data/profiles/{safe_name}_patents.json

Run:
  python scripts/fetch_patent_citations.py \
    --patents "US10234567,US9876543" \
    --author-name "Your Name"
"""

import argparse
import json
import re
import time
from pathlib import Path

import requests

DATA_DIR   = Path(__file__).parent.parent / "data" / "profiles"
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "output"
DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

TIER1_COMPANIES = {
    "google", "apple", "microsoft", "amazon", "meta", "nvidia", "intel",
    "qualcomm", "samsung", "sony", "ibm", "oracle", "cisco", "broadcom",
    "tesla", "ford", "gm", "toyota", "honda", "bosch", "siemens",
    "ge", "honeywell", "3m", "raytheon", "lockheed", "boeing", "spacex",
    "openai", "anthropic", "deepmind", "baidu", "alibaba", "tencent",
    "huawei", "ericsson", "nokia",
}
TIER2_COMPANIES = {
    "university", "college", "institute", "lab", "national laboratory",
    "mit", "stanford", "caltech", "cmu", "harvard", "berkeley",
    "research center", "r&d",
}


# ─── GOOGLE PATENTS SCRAPING ──────────────────────────────────────────────────

def normalize_patent(num: str) -> str:
    num = num.strip().upper()
    if not num.startswith("US"):
        num = "US" + num
    # Add B2 suffix if no kind code
    if not re.search(r"[A-Z]\d*$", num):
        num += "B2"
    return num


def get_forward_citations(patent_num: str) -> list[str]:
    """Return list of patent numbers that cite this patent."""
    patent_num = normalize_patent(patent_num)
    url = f"https://patents.google.com/patent/{patent_num}/en"
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200:
            return []
    except Exception:
        return []

    html = r.text

    # Find cited-by section
    cb_start = html.find('id="citedBy"')
    cb_end   = html.find('id="', cb_start + 1) if cb_start > 0 else len(html)
    section  = html[cb_start:cb_end] if cb_start > 0 else html

    citing = list(set(re.findall(r"US\d{7,8}[A-Z]\d*", section)))
    return citing[:30]


def get_patent_info(patent_num: str) -> dict:
    """Get title, inventors, assignee for a patent."""
    patent_num = normalize_patent(patent_num)
    url = f"https://patents.google.com/patent/{patent_num}/en"
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200:
            return {"patent": patent_num, "title": "", "inventors": [], "assignee": ""}
    except Exception:
        return {"patent": patent_num, "title": "", "inventors": [], "assignee": ""}

    html = r.text

    inventors = re.findall(r'meta name="DC\.contributor" content="([^"]+)"', html)
    # Filter out non-person entries (companies sometimes appear here)
    inventors = [i for i in inventors if not any(
        w in i.lower() for w in ["inc", "corp", "ltd", "llc", "co.", "company"]
    )]

    assignee_m = re.search(r'class="[^"]*patent-bibdata-value[^"]*"[^>]*>\s*<span[^>]*>([^<]+)</span>', html)
    # Simpler assignee extraction
    assignees = re.findall(r'meta name="DC\.publisher" content="([^"]+)"', html)
    assignee  = assignees[0] if assignees else ""

    title_m = re.search(r'meta name="DC\.title" content="([^"]+)"', html)
    title   = title_m.group(1).strip() if title_m else patent_num

    # Try to get filing year
    year_m = re.search(r'Publication date.*?(\d{4})', html[:3000])
    year   = int(year_m.group(1)) if year_m else 0

    return {
        "patent":    patent_num,
        "title":     title,
        "inventors": inventors,
        "assignee":  assignee,
        "year":      year,
    }


def get_inventor_patent_count(inventor_name: str) -> int:
    """Estimate inventor's patent count via Google Patents search."""
    try:
        url = f"https://patents.google.com/xhr/query?url=inventor%3A%22{requests.utils.quote(inventor_name)}%22&exp=&download=false"
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            data = r.json()
            return data.get("results", {}).get("total_num_patents", 0)
    except Exception:
        pass
    return 0


# ─── SCORING ─────────────────────────────────────────────────────────────────

def company_tier(assignee: str) -> int:
    if not assignee:
        return 0
    a = assignee.lower()
    if any(t in a for t in TIER1_COMPANIES):
        return 3
    if any(t in a for t in TIER2_COMPANIES):
        return 2
    if len(assignee) > 3:
        return 1
    return 0


def score_candidate(c: dict) -> float:
    s = 0

    # Company tier (0/10/20/30)
    s += company_tier(c.get("assignee", "")) * 10

    # Patent count proxy (inventor productivity)
    s += min(c.get("patent_count", 0) // 3, 20)

    # Recency
    year = c.get("citing_year", 0)
    if year >= 2022:
        s += 15
    elif year >= 2019:
        s += 8

    # Cited multiple of your patents
    if c.get("cite_count", 1) >= 2:
        s += 15

    # Has assignee (not individual inventor)
    if c.get("assignee"):
        s += 5

    return round(s, 1)


def save_tracker(candidates: list[dict], safe_name: str, author_name: str,
                 patent_numbers: list[str]) -> None:
    lines = [
        f"# Recommender Tracker — {author_name} (Patent path)\n",
        f"_Top {len(candidates)} inventors from forward citations of: {', '.join(patent_numbers)}_\n",
        "---\n",
    ]
    for i, c in enumerate(candidates, 1):
        tier_label = ["", "[company]", "[university]", "[TIER1]"][
            min(company_tier(c.get("assignee", "")), 3)]
        lines += [
            f"## {i}. {c['name']}  (Score: {c.get('score', 0)})",
            f"**Company:** {c.get('assignee', '—')} {tier_label}  ",
            f"**Cited patent:** {c.get('citing_patent', '?')} ({c.get('citing_year', '?')})  ",
            f"**Patent title:** _{c.get('citing_title', '')[:80]}_  ",
            f"**Inventor patents:** {c.get('patent_count', 0)}  Cited yours: {c.get('cite_count', 1)}x  ",
            "- [ ] Contacted  - [ ] Replied  - [ ] Agreed\n",
            "---\n",
        ]
    out = OUTPUT_DIR / f"{safe_name}_patents_tracker.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Tracker --> {out}")


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def run(patent_numbers: list[str], author_name: str) -> list[dict]:
    print(f"\nPatent Citation Recommender Finder")
    print(f"Applicant: {author_name}")
    print(f"Patents:   {patent_numbers}\n")

    all_citing: dict[str, dict] = {}  # inventor_name → candidate

    for pat in patent_numbers:
        norm = normalize_patent(pat)
        print(f"[1] Finding forward citations for {norm}...")
        citing_patents = get_forward_citations(norm)
        print(f"    Found {len(citing_patents)} citing patents")
        time.sleep(1)

        for i, citing_pat in enumerate(citing_patents):
            print(f"    [{i+1}/{len(citing_patents)}] {citing_pat}...", end=" ")
            info = get_patent_info(citing_pat)
            print(f"{info.get('assignee','no assignee')[:40]}")

            for inventor in info.get("inventors", []):
                if not inventor or len(inventor) < 3:
                    continue
                key = inventor.lower().strip()
                if key in all_citing:
                    all_citing[key]["cite_count"]   += 1
                    all_citing[key]["citing_patents"].append(citing_pat)
                else:
                    all_citing[key] = {
                        "name":            inventor,
                        "assignee":        info.get("assignee", ""),
                        "citing_patent":   citing_pat,
                        "citing_patents":  [citing_pat],
                        "citing_title":    info.get("title", ""),
                        "citing_year":     info.get("year", 0),
                        "cite_count":      1,
                        "patent_count":    0,
                    }
            time.sleep(0.8)

    candidates = list(all_citing.values())
    print(f"\nTotal unique inventors found: {len(candidates)}")

    # Filter out the applicant themselves
    applicant_lower = author_name.lower()
    candidates = [c for c in candidates
                  if applicant_lower not in c["name"].lower()]

    # Sort by cite_count + assignee before expensive patent count lookup
    candidates.sort(key=lambda x: (x["cite_count"],
                                   company_tier(x.get("assignee", ""))),
                    reverse=True)

    # Enrich top 30 with patent count
    enrich_limit = min(30, len(candidates))
    print(f"Fetching patent counts for top {enrich_limit} inventors...")
    for i, c in enumerate(candidates[:enrich_limit]):
        if i % 10 == 0:
            print(f"  {i}/{enrich_limit}...")
        c["patent_count"] = get_inventor_patent_count(c["name"])
        time.sleep(0.5)

    # Score all
    for c in candidates:
        c["score"] = score_candidate(c)
    candidates.sort(key=lambda x: x["score"], reverse=True)

    # Save
    safe = re.sub(r"[^\w]", "_", author_name.lower())
    out  = DATA_DIR / f"{safe}_patents.json"
    out.write_text(
        json.dumps({"author_id": safe, "applicant_name": author_name,
                    "source": "patents", "citing_authors": candidates},
                   indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    print(f"\nSaved --> {out}")

    # Print top 15
    print(f"\nTOP 15 CANDIDATES")
    print("-" * 70)
    for i, c in enumerate(candidates[:15], 1):
        tier = ["", "[company]", "[university]", "[TIER1]"][
            min(company_tier(c.get("assignee", "")), 3)]
        print(f"{i:2}. [{c['score']:3}]  {c['name'][:28]:28}  {tier}")
        if c.get("assignee"):
            print(f"       Company:  {c['assignee'][:55]}")
        print(f"       Cited in: {c.get('citing_title','')[:60]}")
        print(f"       Year: {c.get('citing_year','?')}  "
              f"Patents: {c.get('patent_count',0)}  "
              f"Cited yours: {c.get('cite_count',1)}x")
        print()

    save_tracker(candidates[:15], safe, author_name, patent_numbers)
    return candidates[:15]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--patents",     required=True,
                        help="Comma-separated patent numbers, e.g. US10234567,US9876543")
    parser.add_argument("--author-name", required=True,
                        help="Applicant full name (to exclude from results)")
    args = parser.parse_args()

    patents = [p.strip() for p in args.patents.split(",") if p.strip()]
    run(patents, args.author_name)
