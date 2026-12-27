# NSE corporate announcements API: filings, dividends, board meetings and bulk deals as JSON

The National Stock Exchange of India has no free developer API for corporate filings: it offers RSS feeds and sells licensed data products. The filing pages on its website do load their tables from JSON endpoints that answer a plain GET without login, key or cookie, and `nse.py` in this repository reads the four most asked for.

On 24 December 2026 one request returned 579 main-board announcements of 23 and 24 December in under three seconds.

| You want | Endpoint under `https://www.nseindia.in/api/` | `nse.py` command |
|---|---|---|
| Announcements (every filing with its PDF) | `corporate-announcements` | `python nse.py announcements` |
| Dividends, bonus issues, splits, rights, buybacks by ex-date | `corporates-corporateActions` | `python nse.py actions --ahead 30` |
| Board meetings to come | `corporate-board-meetings` | `python nse.py meetings --ahead 14` |
| Bulk deals, block deals, short selling | `historicalOR/bulk-block-short-deals` | `python nse.py deals --kind bulk --from 2026-12-01` |

Python 3.9 or newer, no packages. Clone the repository or copy the one file.

## In curl

```bash
curl -sL -A "Mozilla/5.0" \
  "https://www.nseindia.in/api/corporate-announcements?index=equities&from_date=23-12-2026&to_date=23-12-2026"
```

Two things in this line are not decoration:

- **The User-Agent.** Python's default one gets no answer at all, the request hangs until it times out. Any browser-like string is answered.
- **The domain and `-L`.** NSE is moving from nseindia.com to nseindia.in. On the morning of 24 December 2026 the .com address first answered by itself and later redirected to .in. Use .in and follow redirects.

## What goes wrong without an error message

1. **The deals list stops at 70 rows.** For 1 to 24 December 2026 the JSON had 70 bulk deals, all of 1 December. With `csv=true` the same request returned 2,897. `nse.py` always asks for the CSV.
2. **A wrong date format returns nothing.** NSE wants `23-12-2026`. For `2026-12-23` it answers HTTP 200 with `{"data":[],"msg":"no data found"}`.
3. **Deals call the dates `from` and `to`,** the other endpoints `from_date` and `to_date`.
4. **Quantities use Indian grouping.** `13,30,449` is 1,330,449.
5. **The action is a sentence, not fields.** `Rights 51:290 @ Premium Rs 73/-`, `Interim Dividend - Re 0.40 Per Share`, `Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share`. `read_action()` turns these into a type, an amount, a ratio and the two face values. It read all 68 actions with an ex-date from 16 November 2026 to 23 January 2027.
6. **One action can be two rows.** Bosch had a 3:1 bonus and a split from Rs 10 to Rs 2 on the same ex-date, 23 December 2026. Adjusting a price history with only one of them is wrong.

## Only new filings

```bash
python nse.py announcements --about dividend --new
```

The first call on 24 December printed 5 rows, the second 0. The ids of the rows it has shown are in `nse_seen.json`. The default range is yesterday and today in India, so that a filing at 23:50 is not lost. `seq_id` identifies a filing. If you only need the headlines of today, NSE's own RSS feed does it too: `https://nsearchives.nseindia.in/content/RSS/Online_announcements.xml`. It has no symbol and no category.

PDFs: `python nse.py files --symbol TCS --save pdf` saves the documents of the filings it finds, one every two seconds.

## Row format

Announcements: `id`, `broadcastAt` (India time with offset), `symbol`, `company`, `isin`, `category` (NSE's own subject), `summary`, `attachmentUrl`, `attachmentSize`, `hasXbrl`.

Actions: `exDate`, `recordDate`, `symbol`, `company`, `isin`, `series`, `purpose`, `actionType`, `amountPerShare`, `ratio`, `faceValueFrom`, `faceValueTo`, `faceValue`.

Meetings: `meetingDate`, `symbol`, `company`, `isin`, `purpose`, `description`, `broadcastAt`, `attachmentUrl`.

Deals: `dealType`, `date`, `symbol`, `company`, `client`, `side`, `quantity`, `price`. Some clients are private persons, so there is no deals file in the samples.

Files in [`sample/`](sample), CSV and JSON each:

- `corporate-actions-ex-dates-2026-11-20-to-2027-01-23`: 45 actions: 21 dividends, 8 interest payments on government bonds, 5 splits, 4 bonus issues, 4 buybacks, 3 rights issues
- `announcements-2026-12-23`: 34 filings of that Wednesday, two at most per category, filings about persons left out

## Other lists on the same site

`index=sme` gives NSE Emerge companies, `debt`, `mf` and `invitsreits` the other segments. Results as numbers, insider trades and named shareholders are not in a JSON list. They are in XBRL files that each filing links to. How to read them is written down in [quarterly results, revenue, profit and EPS](https://dev.to/daemondata/is-there-an-nse-api-for-quarterly-results-revenue-profit-and-eps-of-indian-companies-as-json-from-3j2o) and [insider trading: promoter and director buys, sells and pledges](https://dev.to/daemondata/is-there-an-nse-insider-trading-api-promoter-and-director-buys-sells-and-pledges-as-json-in-python-9en).

## Script or service

For a personal alert, a notebook or a dividend calendar, `nse.py` is enough. Run it from cron every few minutes at most; days in the past do not change, so keep them.

If the job is a product, with somebody waiting for each filing, look at the hosted version I run: [NSE Corporate Announcements API](https://apify.com/data_daemon/nse-corporate-announcements). It opens the XBRL files (financial results, insider trades, shareholders), keeps the memory of the feed, and costs **$0.005 per row** on Apify's Free and Starter plans, 15% less on Scale and 30% less on Business (24 December 2026). No start fee, and a run without news costs nothing. As a measure: October 2026 had 14,045 main-board announcements, about $70. `hosted.py` calls it, with a free `quote` first.

A `quote` prints the Actor’s `ESTIMATE` record, including any reports it could not count. Check the date range, row estimate and timeout before running a paid command. Set `--timeout` in seconds for longer runs.

```bash
python hosted.py quote --reports announcements --symbols TCS --from 2026-12-01 --to 2026-12-07
```

For a daily `feed`, keep the same `--name` and filters. Change `--out` for the next delivery. Keep any partial file because the feed may already remember those filings.

Keep `apify_export.py` next to `hosted.py`. Set `APIFY_TOKEN` in the environment. Each paid order needs an explicit `--max-cost` in USD. Use a fresh `--out` file for **each new order**. Keep its `.receipt.json` private. It contains your inputs and the run and dataset IDs once confirmed.

If the connection breaks, repeat the exact command from the same folder with its receipt intact. It can finish downloading the same run. If the start was unconfirmed, check Apify Console before ordering again. To recover a known dataset, use `python hosted.py reread DATASET_ID --out recovered.json`. This starts no Actor.

Existing files are preserved. A failed run, a charge limit or an unverified count gives a nonzero exit. If rows were recovered, look for `.partial.json` and check the run message before using them.

An MCP client can use it as a tool: `https://mcp.apify.com/?tools=data_daemon/nse-corporate-announcements`, with an Apify token as bearer token.

---

MIT licence for the code. NSE does not document these endpoints and is not connected with this repository. Its licensed data products are on its website. Nothing here is investment advice.
