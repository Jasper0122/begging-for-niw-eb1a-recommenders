"""
Step 3: Score + rank citing authors as recommender candidates
Output: data/output/{author_id}_candidates.json
        data/output/{author_id}_candidates.md
"""

import argparse
import json
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent.parent / "data" / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def score(candidate: dict, applicant_name: str) -> float:
    s = 0
    s += min(candidate.get("h_index", 0) * 2, 30)       # seniority
    s += min(candidate.get("works_count", 0) / 10, 10)  # productivity
    if candidate.get("institution"):
        s += 10                                          # has affiliation
    year = candidate.get("citing_year", 0)
    if year >= 2020:
        s += 15
    elif year >= 2017:
        s += 8
    if applicant_name.lower() not in candidate.get("name", "").lower():
        s += 10                                          # not the applicant
    if candidate.get("cite_count", 1) >= 2:
        s += 10                                          # cited multiple papers
    return round(s, 1)


def run(citations_path: str, top_n: int = 15) -> list[dict]:
    data = json.loads(Path(citations_path).read_text(encoding="utf-8"))
    author_id      = data["author_id"]
    applicant_name = data["applicant_name"]
    candidates     = data["citing_authors"]

    for c in candidates:
        c["score"] = score(c, applicant_name)

    candidates.sort(key=lambda x: x["score"], reverse=True)
    top = candidates[:top_n]

    # JSON output
    out_json = OUTPUT_DIR / f"{author_id}_candidates.json"
    out_json.write_text(
        json.dumps({"author_id": author_id, "applicant_name": applicant_name,
                    "candidates": top}, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    # Markdown output
    lines = [
        f"# Recommender Candidates — {applicant_name}\n",
        f"_Top {top_n} of {len(candidates)} citing authors, ranked by score_\n",
        "---\n",
    ]
    for i, c in enumerate(top, 1):
        lines += [
            f"## {i}. {c['name']}  (Score: {c['score']}/100)",
            f"**Institution:** {c.get('institution', '—')}  ",
            f"**h-index:** {c.get('h_index', '?')}  ",
            f"**Cited your work:** {c.get('cite_count', 1)}x  ",
            f"**Last cite:** {c.get('citing_year', '?')}  ",
            f"**Paper:** _{c.get('citing_paper', '')[:80]}_\n",
            "- [ ] Contacted  - [ ] Replied  - [ ] Agreed\n",
            "---\n",
        ]

    out_md = OUTPUT_DIR / f"{author_id}_candidates.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")

    print(f"Saved → {out_json}")
    print(f"Saved → {out_md}")
    print(f"\nTop 5:")
    for c in top[:5]:
        print(f"  {c['score']:5.1f}  {c['name']} ({c.get('institution','')[:40]})")

    return top


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--citations", required=True, help="Path to citations JSON")
    parser.add_argument("--top", type=int, default=15)
    args = parser.parse_args()
    run(args.citations, args.top)
