"""NSE India corporate filings from the JSON endpoints behind nseindia.in: announcements, actions, meetings, deals.

Python 3.9+, standard library only, no key and no cookie.

    python nse.py announcements                                  # today and yesterday, whole main board
    python nse.py announcements --symbol RELIANCE --from 2026-01-01
    python nse.py announcements --about "Dividend" --new         # only filings not seen before (nse_seen.json)
    python nse.py actions --ahead 30                             # ex-dates of the next 30 days: dividends, bonus, splits
    python nse.py meetings --ahead 14                            # board meetings to come
    python nse.py deals --kind bulk --from 2026-12-01            # bulk, block or short: the full range, not 70 rows
    python nse.py files --symbol RELIANCE --save pdf             # download the PDFs of the filings found

Add --csv NAME or --json NAME to any of them to save the rows. Dates are India dates, YYYY-MM-DD.
"""
import argparse
import csv
import datetime as dt
import html
import io
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

API = "https://www.nseindia.in/api"        # nseindia.com still answers, sometimes with a redirect to .in
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json, text/plain, */*"}   # Python's own UA gets no answer
INDIA = dt.timezone(dt.timedelta(hours=5, minutes=30))
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
SEEN = pathlib.Path("nse_seen.json")


def fetch(url, tries=3):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as answer:
                return answer.read()
        except OSError as error:
            if attempt == tries - 1:
                raise SystemExit(f"{url.split('?')[0]} did not answer: {error}")
            time.sleep(5 * (attempt + 1))


def get(path, **query):
    text = fetch(f"{API}/{path}?{urllib.parse.urlencode({k: v for k, v in query.items() if v})}").decode("utf-8-sig")
    if query.get("csv"):
        return [{k.strip(): v.strip() for k, v in row.items() if k} for row in csv.DictReader(io.StringIO(text))]
    if not text.startswith(("[", "{")):
        raise SystemExit(f"NSE answered: {text[:200]}")          # for example "Missing index"
    data = json.loads(text)
    return data if isinstance(data, list) else data.get("data") or []     # {"data": [], "msg": "no data found"}


def when(text):
    """'23-Dec-2026 19:10:58' -> '2026-12-23T19:10:58+05:30', '23-Dec-2026' -> '2026-12-23', '-' -> None."""
    m = re.match(r"(\d{1,2})-(\w{3})-(\d{4})(?: (\d\d:\d\d(?::\d\d)?))?", text or "")
    if not m:
        return None
    day = f"{m[3]}-{MONTHS[m[2].lower()]:02}-{int(m[1]):02}"
    return f"{day}T{m[4] if len(m[4]) > 5 else m[4] + ':00'}+05:30" if m[4] else day


def number(text):
    try:
        return float(str(text).replace(",", ""))             # 13,30,449 is Indian grouping for 1330449
    except ValueError:
        return None


def empty_to_none(row):
    return {k: None if isinstance(v, str) and v.strip() in ("", "-") else v for k, v in row.items()}


def announcements(first, last, index="equities", symbol=None):
    for r in get("corporate-announcements", index=index, from_date=f"{first:%d-%m-%Y}", to_date=f"{last:%d-%m-%Y}", symbol=symbol):
        yield empty_to_none({
            "id": r["seq_id"], "broadcastAt": when(r["an_dt"]), "symbol": r["symbol"], "company": r["sm_name"], "isin": r["sm_isin"],
            "category": r["desc"], "summary": " ".join(html.unescape(r["attchmntText"] or "").split()), "attachmentUrl": r["attchmntFile"],
            "attachmentSize": r.get("attFileSize") or r.get("fileSize"), "hasXbrl": r.get("hasXbrl")})


KINDS = [("distribution", "distribution"), ("dividend", "dividend"), ("bonus", "bonus"), (r"split|sub-?\s?division", "split"),
         ("rights", "rights"), (r"buy\s?-?back", "buyback"), ("demerger", "demerger"), (r"amalgamation|merger|arrangement", "merger"),
         ("consolidation", "consolidation"), ("reduction", "capitalReduction"), ("interest", "interestPayment"), ("redemption", "redemption")]
RUPEES = r"r[se]\.?\s*([\d,]+(?:\.\d+)?)"


def read_action(purpose):
    """NSE writes the action as free text: 'Interim Dividend - Rs 2.50 Per Share', 'Bonus 1:1', 'Rights 3:8 @ Premium Re 0.50/-'."""
    kind = next((name for pattern, name in KINDS if re.search(pattern, purpose, re.I)), "other")
    out = {"actionType": kind, "amountPerShare": None, "ratio": None, "faceValueFrom": None, "faceValueTo": None}
    if kind == "dividend":           # an interim and a special dividend can share one line: add them up
        amounts = re.findall(RUPEES + r"\s*(?:/-)?\s*per\s+share", purpose, re.I)
        out["amountPerShare"] = round(sum(number(a) for a in amounts), 4) if amounts else None
    elif kind == "distribution":     # the first amount is the total, the rest of the sentence splits it
        m = re.search(r"distribution\s*-?\s*" + RUPEES, purpose, re.I)
        out["amountPerShare"] = number(m[1]) if m else None
    elif kind in ("bonus", "rights"):
        m = re.search(r"(\d+)\s*:\s*(\d+)", purpose)
        out["ratio"] = f"{m[1]}:{m[2]}" if m else None
    elif kind == "split":
        m = re.search("from " + RUPEES + ".*?to " + RUPEES, purpose, re.I)
        if m:
            out["faceValueFrom"], out["faceValueTo"] = number(m[1]), number(m[2])
    return out


def actions(first, last, index="equities", symbol=None):
    """The dates are ex-dates, so a range in the future is a calendar."""
    for r in get("corporates-corporateActions", index=index, from_date=f"{first:%d-%m-%Y}", to_date=f"{last:%d-%m-%Y}", symbol=symbol):
        yield empty_to_none({"exDate": when(r["exDate"]), "recordDate": when(r["recDate"]), "symbol": r["symbol"], "company": r["comp"],
                             "isin": r["isin"], "series": r["series"], "purpose": r["subject"], **read_action(r["subject"]),
                             "faceValue": number(r["faceVal"])})


def meetings(first, last, index="equities", symbol=None):
    for r in get("corporate-board-meetings", index=index, from_date=f"{first:%d-%m-%Y}", to_date=f"{last:%d-%m-%Y}", symbol=symbol):
        yield empty_to_none({"meetingDate": when(r["bm_date"]), "symbol": r["bm_symbol"], "company": r["sm_name"], "isin": r.get("sm_isin"),
                             "purpose": r["bm_purpose"], "description": " ".join((r["bm_desc"] or "").split()),
                             "broadcastAt": when(r["bm_timestamp"]), "attachmentUrl": r.get("attachment")})


def deals(first, last, kind="bulk"):
    """csv=true matters: the JSON of this endpoint stops at 70 rows and does not say so."""
    option = {"bulk": "bulk_deals", "block": "block_deals", "short": "short_selling"}[kind]
    for r in get("historicalOR/bulk-block-short-deals", optionType=option, **{"from": f"{first:%d-%m-%Y}", "to": f"{last:%d-%m-%Y}"}, csv="true"):
        price = r.get("Trade Price / Wght. Avg. Price")
        yield empty_to_none({"dealType": kind, "date": when(r["Date"]), "symbol": r["Symbol"], "company": r["Security Name"],
                             "client": r.get("Client Name"), "side": r.get("Buy / Sell"),
                             "quantity": int(number(r.get("Quantity Traded") or r.get("Quantity")) or 0), "price": number(price) if price else None})


def only_new(rows):
    """Drops the filings whose ids are in nse_seen.json. Ask for two days, or a late filing is missed."""
    seen = set(json.loads(SEEN.read_text())) if SEEN.exists() else set()
    return [r for r in rows if str(r["id"]) not in seen]


def remember(rows):
    """Called after the output is written, so that a run that fails loses nothing."""
    seen = set(json.loads(SEEN.read_text())) if SEEN.exists() else set()
    SEEN.write_text(json.dumps(sorted(seen | {str(r["id"]) for r in rows})))


def main():
    today = dt.datetime.now(INDIA).date()
    ap = argparse.ArgumentParser(description="NSE India corporate filings")
    ap.add_argument("what", choices=["announcements", "actions", "meetings", "deals", "files"])
    ap.add_argument("--from", dest="first", type=dt.date.fromisoformat)
    ap.add_argument("--to", dest="last", type=dt.date.fromisoformat)
    ap.add_argument("--ahead", type=int, default=30, help="days ahead for actions and meetings")
    ap.add_argument("--symbol")
    ap.add_argument("--index", default="equities", help="equities, sme, debt, mf or invitsreits")
    ap.add_argument("--about", help="keep rows with this word in the category, purpose, summary or company")
    ap.add_argument("--kind", choices=["bulk", "block", "short"], default="bulk")
    ap.add_argument("--new", action="store_true", help="announcements: only filings not shown before")
    ap.add_argument("--save", metavar="FOLDER", help="files: where the PDFs go")
    ap.add_argument("--csv")
    ap.add_argument("--json")
    ap.add_argument("--show", type=int, default=10, help="rows to print")
    a = ap.parse_args()
    if a.what in ("actions", "meetings"):
        first = a.first or today
        last = a.last or max(first, today) + dt.timedelta(days=a.ahead)
    else:
        last = a.last or today
        first = a.first or last - dt.timedelta(days=1)
    if first > last:
        sys.exit("The first date is after the last.")
    if a.what == "deals":
        rows = [r for r in deals(first, last, a.kind) if not a.symbol or r["symbol"] == a.symbol]
    else:
        read = {"announcements": announcements, "files": announcements, "actions": actions, "meetings": meetings}[a.what]
        rows = list(read(first, last, a.index, a.symbol))
    if a.about:
        word = a.about.casefold()
        rows = [r for r in rows if word in " ".join(str(r.get(k)) for k in ("category", "purpose", "summary", "description", "company")).casefold()]
    if a.new:
        if a.what != "announcements":
            sys.exit("--new works with announcements, the other lists have no id.")
        rows = only_new(rows)
    print(f"{len(rows):,} rows, {first} to {last}")
    if a.what == "files":
        folder = pathlib.Path(a.save or "pdf")
        folder.mkdir(parents=True, exist_ok=True)
        for r in rows:
            url = r["attachmentUrl"]
            if url and not (folder / url.rsplit("/", 1)[-1]).exists():
                (folder / url.rsplit("/", 1)[-1]).write_bytes(fetch(url))
                time.sleep(2)
        print(f"{len(list(folder.iterdir()))} files in {folder}")
    for r in rows[:a.show]:
        print(" | ".join(str(v)[:90] for k, v in r.items() if v is not None and k not in ("id", "isin", "attachmentUrl", "hasXbrl", "series")))
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.csv and rows:
        with open(a.csv, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, rows[0])
            w.writeheader()
            w.writerows(rows)
    if a.new:
        remember(rows)


if __name__ == "__main__":
    main()
