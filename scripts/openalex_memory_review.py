"""Rebuild a bounded, ranked OpenAlex discovery sample. No PDFs or abstracts stored."""
import argparse
import csv
import json
import os
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

QUERIES = {
    "procedure": '"ALFWorld" AND "procedural memory"',
    "budget": '"ALFWorld" AND "step budget" AND "memory"',
    "skills": '"ALFWorld" AND "skill" AND "trajectory" AND "memory"',
    "placebo": '"ALFWorld" AND "placebo"',
    "filler": '"agent memory" AND "token-matched"',
    "transfer": '"ScienceWorld" AND "procedural memory"',
    "craft": '"TextCraft" AND "memory" AND "agent"',
    "stale": '"stale memory" AND "LLM agents"',
    "conflict": '"memory conflict" AND "language agents"',
    "update": '"knowledge updates" AND "long-term memory" AND "agent"',
    "abstain": '"memory benchmark" AND "abstention" AND "LLM"',
    "retrieval": '"when to retrieve" AND "language agents" AND "memory"',
    "belief": '"belief state" AND "procedural memory" AND "agent"',
    "failure": '"learning from failures" AND "ALFWorld"',
    "compression": '"trajectory compression" AND "LLM agents"',
    "negative": '"agent memory" AND "negative transfer"',
    "online": '"online" AND "experience memory" AND "LLM agent"',
    "lifelong": '"continual learning" AND "memory" AND "web agents"',
    "benchmark": '"procedural memory" AND "benchmark" AND "language agents"',
    "economy": '"agent evaluation" AND "token efficiency" AND "success rate"',
    "navigation": '"episodic memory" AND "partial observability" AND "LLM agents"',
    "evidence": '"language agents" AND "memory" AND "provenance"',
    "control": '"ALFWorld" AND "random retrieval"',
    "workflow": '"workflow memory" AND "LLM agents"',
}


def search(query, until, size):
    params = dict(search=query, per_page=size, sort="relevance_score:desc",
                  filter="from_publication_date:2022-01-01,to_publication_date:" + until,
                  select="id,title,doi,publication_date,is_retracted")
    if os.getenv("OPENALEX_API_KEY"):
        params["api_key"] = os.environ["OPENALEX_API_KEY"]
    for attempt in range(3):
        try:
            with urlopen("https://api.openalex.org/works?" + urlencode(params), timeout=30) as data:
                return json.load(data)["results"]
        except (HTTPError, URLError, TimeoutError, ValueError) as err:
            code = getattr(err, "code", "transport")
            if attempt == 2 or code in (400, 401, 403):
                raise SystemExit(f"Search failed ({code}). Check OpenAlex access and quota.") from None
            time.sleep(2 ** attempt)


def merge(rows, query, hits):
    for rank, hit in enumerate(hits, 1):
        if hit["is_retracted"] or not hit.get("title"):
            continue
        key = (hit.get("doi") or hit["id"]).lower()
        title = re.sub(r"\s+", " ", hit["title"]).strip()
        if title.startswith(("=", "+", "-", "@")):
            title = "'" + title
        item = rows.setdefault(key, [hit["id"], hit.get("doi") or "", hit["publication_date"], title, []])
        item[-1].append(f"{query}:{rank}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--until", default="2026-12-13")
    parser.add_argument("--size", type=int, default=30, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--output", required=True, help="new CSV path (never overwritten)")
    args = parser.parse_args()
    rows = {}
    for key, q in QUERIES.items():
        hits = search(q, args.until, args.size)
        merge(rows, key, hits)
        print(key, len(hits), file=sys.stderr, flush=True)
        time.sleep(0.25)
    with open(args.output, "x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["openalex", "doi", "publication_date", "title", "query_ranks"])
        for key in sorted(rows):
            *fields, ranks = rows[key]
            writer.writerow([*fields, " ".join(ranks)])
    print(len(rows), "unique DOI or work identifiers")


if __name__ == "__main__":
    main()
