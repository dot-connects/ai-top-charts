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

The weekly GitHub Action refreshes store figures and link status, and opens an issue labelled `review` with headlines worth reading.
