# Adding or changing a record

1. Find the original source and copy the exact sentence. A figure needs: metric, value, date it refers to, source name and link, and who vouches for it.
2. Pick the metric by what was counted. People: `cumulative_visitors`, `cumulative_users`, `members` (accounts too), `daily_peak`, `monthly_active`. Times: `plays`, `downloads`, `play_installs_floor`, `copies_sold`. Never decides the size: `visits`, `pageviews`, `package_downloads`, `ios_ratings`, `hn_points`, revenue.
3. A week or a month is not a total: add `label` and `labelEn`. An average is not a peak. Never add two figures together.
4. `trust`: `store` we saw it, `press` a news outlet, `maker` the maker or a tool vendor, `retold` a second-hand repeat.
5. `aiEvidence.url` must say AI built it. `full` means nearly all of it. A version built by a hired developer does not count.
6. `buildSpan` is the first version, not a later port. `makerType` stays null when the source is unclear.
7. No private people's names, ages, schools or employers. Neutral wording. Korean in 해요체; English written for native readers.
8. `python -m unittest discover tests`, `python build.py`, commit `data` and `docs`.
9. Someone who did not collect the figure re-reads the source before it goes live. Every round so far found mistakes.

New entries come from an automatic pipeline kept outside this repo; its commits touch only `data/` and `static/thumbs/`.

## Version 2 fields

- `use`: any of `web` (works in the browser), `android`, `iphone`, `pc`. Empty means the product is kept in the data but not shown.
- `static/thumbs/<id>.webp`: 640x360. Prefer the site's own share image; otherwise its first screen, without a pop-up. The build stops when a shown product has no picture.
- `category`: one of the seven stored words. Pages show four groups (`GROUPS` in `charts.py`): games, fun, everyday, tools. Ask "what does the visitor do there?".
- `adult`: `true` when the service says it is for adults only. It stays listed but is kept off the front shelves and the random button.
- `closed`: the date we found it closed. Closed products leave every chart.
- `launched`: only when a source gives it. Unknown dates never count as new.
- `oldUrl`: set it when a product changes address, or the move is charted as a sudden rise.
- `story`, `storyEn`: two or three plain sentences written only from what the product's own page shows. No usage figures, no maker's name; "you must sign up" only when the page says so. Leave it empty when the page cannot be read.
- `aiEvidence.kind`: `built_by_ai`, `built_with_ai`, `tool_tag`, `badge` or `press`. It decides the words a visitor sees.
