"""NSE filings through the hosted Actor: the reports nse.py does not read, and a feed that never sends a filing twice.

Python 3.9+, standard library only. Set APIFY_TOKEN (Apify Console > Settings > API & Integrations).

    python hosted.py quote --reports financialResults --symbols INFY,TCS --from 2026-04-01   # free row count and cost
    python hosted.py read  --reports financialResults --symbols INFY,TCS --from 2026-04-01 --max-cost 0.5
    python hosted.py feed  --reports announcements --words order,contract --name orders --max-cost 1
    python hosted.py reread DATASET_ID                                                        # no charge

Reports: announcements, corporateActions, boardMeetings, eventCalendar, deals, creditRatings, shareholdingPatterns,
offerDocuments, insiderTrading, takeoverDisclosures, financialResults, shareholders. $0.005 a row, nothing for an empty run.
"""
import argparse
import json
import os
import pathlib
import sys
import urllib.parse
import urllib.request

API = "https://api.apify.com/v2"
ACTOR = "data_daemon~nse-corporate-announcements"


def api(method, path, body=None, **query):
    token = os.environ.get("APIFY_TOKEN") or sys.exit("Set APIFY_TOKEN first.")
    url = f"{API}{path}" + (f"?{urllib.parse.urlencode(query)}" if query else "")
    request = urllib.request.Request(url, None if body is None else json.dumps(body).encode(),
                                     {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(request, timeout=120) as answer:
        return json.load(answer)


def run(actor_input, max_cost):
    job = api("POST", f"/acts/{ACTOR}/runs", actor_input, maxTotalChargeUsd=max_cost)["data"]
    while job["status"] in ("READY", "RUNNING", "TIMING-OUT", "ABORTING"):
        job = api("GET", f"/actor-runs/{job['id']}", waitForFinish=60)["data"]
    print(f"{job['status']}: {job.get('statusMessage') or ''} (dataset {job['defaultDatasetId']})", file=sys.stderr)
    return api("GET", f"/datasets/{job['defaultDatasetId']}/items", clean=1, format="json")


def main():
    split = lambda text: [x.strip() for x in text.split(",") if x.strip()]
    ap = argparse.ArgumentParser()
    ap.add_argument("job", choices=["quote", "read", "feed", "reread"])
    ap.add_argument("dataset", nargs="?")
    ap.add_argument("--reports", type=split, default=["announcements"])
    ap.add_argument("--symbols", type=split, default=[], help="NSE symbols, ISINs or company names, comma separated")
    ap.add_argument("--words", type=split, default=[], help="keep rows with one of these words in company, category or summary")
    ap.add_argument("--from", dest="first")
    ap.add_argument("--to", dest="last")
    ap.add_argument("--name", default="nse-feed", help="feed: name of its memory, one per watchlist")
    ap.add_argument("--max-cost", type=float, default=0.5, help="most the run may cost, in USD")
    ap.add_argument("--out", default="nse-rows.json")
    a = ap.parse_args()
    if a.job == "reread":
        rows = api("GET", f"/datasets/{a.dataset or ap.error('reread needs a dataset id')}/items", clean=1, format="json")
    else:
        job = {"reports": a.reports, "symbols": a.symbols, "keywords": a.words, "maxItems": 0}
        job.update({k: v for k, v in (("fromDate", a.first), ("toDate", a.last)) if v})
        if a.job == "quote":
            job["estimateOnly"] = True
        if a.job == "feed":
            job.update({"onlyNew": True, "stateName": a.name, "daysBack": 2})
        rows = run(job, a.max_cost)
    if a.job != "quote":
        pathlib.Path(a.out).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(rows):,} rows -> {a.out}")


if __name__ == "__main__":
    main()
