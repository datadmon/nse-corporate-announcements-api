"""NSE filings through the hosted Actor: additional reports and a feed that remembers delivered filings.

Python 3.9+, standard library only. Set APIFY_TOKEN (Apify Console > Settings > API & Integrations).

    python hosted.py quote --reports financialResults --symbols INFY,TCS --from 2026-04-01   # free row count and cost
    python hosted.py read  --reports financialResults --symbols INFY,TCS --from 2026-04-01 --max-cost 0.5
    python hosted.py feed  --reports announcements --words order,contract --name orders --max-cost 1
    python hosted.py reread DATASET_ID                                                        # no charge

Reports: announcements, corporateActions, boardMeetings, eventCalendar, deals, creditRatings, shareholdingPatterns,
offerDocuments, insiderTrading, takeoverDisclosures, financialResults, shareholders. $0.005 a row, nothing for an empty run.
"""
import argparse
import re

from apify_export import add_options, check_dates, execute, main_guard

ACTOR = "data_daemon~nse-corporate-announcements"
ACTOR_ID = "eSClXUsJuOu5RdzmW"
EVENTS = ("filing",)

REPORTS = {"announcements", "corporateActions", "boardMeetings", "eventCalendar", "deals",
           "creditRatings", "shareholdingPatterns", "offerDocuments", "insiderTrading",
           "takeoverDisclosures", "financialResults", "shareholders"}


def complete(run, count, job):
    """NSE reports each filing count in the terminal message, including zero matches."""
    message = (run.get("statusMessage") or "").strip()
    if not message.endswith(".") or len(message) >= 1000 or re.search(
        r"stopped|capped|not started|not read|incomplete|input notes|resurrect|before the stop|"
        r"could not|nothing was read|set maxItems|; then |failed|error|unavailable", message, re.I
    ):
        return False
    if count and not message.startswith("Saved "):
        return False
    # A no-match statement can include a semicolon and the number read in parentheses.
    parts = re.split(r"; (?![0-9,]+ read\))", message.removeprefix("Saved ")[:-1])
    if job and len(parts) != len(set(job["reports"])):
        return False
    total = 0
    for part in parts:
        pair = re.match(r"^([0-9,]+) [A-Za-z ]+ \([^)]+\)", part)
        if pair:
            total += int(pair[1].replace(",", ""))
        elif not re.match(r"^no (new )?[A-Za-z ]+ (on NSE for |match the filters \(|\(.+\): )", part, re.I):
            return False
    return total == count


def main():
    def split(text):
        parts = [x.strip() for x in text.split(",") if x.strip()]
        if not parts:
            raise argparse.ArgumentTypeError("supply at least one value")
        return parts

    ap = argparse.ArgumentParser()
    ap.add_argument("job", choices=["quote", "read", "feed", "reread"])
    ap.add_argument("dataset", nargs="?")
    ap.add_argument("--reports", type=split, default=["announcements"])
    ap.add_argument("--symbols", type=split, default=[], help="NSE symbols, ISINs or company names, comma separated")
    ap.add_argument("--words", type=split, default=[], help="keep rows with one of these words in company, category or summary")
    ap.add_argument("--from", dest="first")
    ap.add_argument("--to", dest="last")
    ap.add_argument("--name", default="nse-feed", help="feed: name of its memory, one per watchlist")
    add_options(ap)
    a = ap.parse_args()
    order = (a, ACTOR, ACTOR_ID, "nse-rows", EVENTS, complete)
    if a.job == "reread":
        if not a.dataset:
            ap.error("reread needs a dataset id")
        return execute(*order, dataset=a.dataset)
    if a.dataset or not a.reports or set(a.reports) - REPORTS:
        ap.error("use --reports with the listed report names")
    check_dates(a.first, a.last)
    job = {"reports": a.reports, "symbols": a.symbols, "keywords": a.words, "maxItems": 0}
    job.update({k: v for k, v in (("fromDate", a.first), ("toDate", a.last)) if v})
    if a.job == "quote":
        job["estimateOnly"] = True
    if a.job == "feed":
        job.update({"onlyNew": True, "stateName": a.name, "daysBack": 2})
    execute(*order, job=job)


if __name__ == "__main__":
    main_guard(main)
