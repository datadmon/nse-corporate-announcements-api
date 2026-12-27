# For agents

- Free and enough for most questions: `python nse.py announcements|actions|meetings|deals`. `--json FILE` for all rows, `--show 0` to keep the output short.
- Filter with `--symbol` (NSE symbol, e.g. `HDFCBANK`), `--about WORD`, `--from`, `--to`. Dates are India dates.
- The corporate-actions dates are ex-dates. A question about "dividends next month" needs `--from` today and `--ahead`.
- Do not switch `deals` to the JSON answer. It is cut at 70 rows.
- Keep the User-Agent header and the .in host.
- `hosted.py read` and `feed` spend money ($0.005 a row). Run `quote` first, show the person the cost, and set `--max-cost`.
- Summaries can hold names of directors or traders. Do not collect them into a file about persons.
- Smoke test: `python nse.py announcements --symbol TCS --from 2026-12-01 --show 3`.

Keep `hosted.py` and `apify_export.py` together. Use a different `--out` for each new paid order. Keep the receipt private. If a download breaks, retry the same command with the same receipt. For an uncertain start, check Console first. Recover with `python hosted.py reread DATASET_ID --out recovered.json`. Never treat a nonzero exit or `.partial.json` as a complete delivery.
