# Decisions

| Date | Decision | Why |
|---|---|---|
| 2026-12-24 | A record room, not a live popularity chart | Sites that rank by their own clicks show how small they are; none show sourced outside numbers |
| 2026-12-24 | Never convert between units. Home groups by smallest proven size; places 1, 2, 3 only within one metric | An exchange rate between visits, members and copies would be an invented number |
| 2026-12-24 | Same metric, same month, two values: the smaller one sets the size | Both are shown, the claim stays safe |
| 2026-12-24 | "New this week" means a new record, not only a new service | About 0.6 services a week publish a number |
| 2026-12-24 | No logos or screenshots of other services, no private makers' names, neutral wording only | Rights and defamation risk |
| 2026-12-24 | The build fails when a number has no source, date or AI evidence link | The promise is kept by code |
| 2026-12-25 | One site, Korean at / and English at /en/, one dataset | Fixes reach both; search strength is not split |
| 2026-12-25 | Sentences on the home and story pages count people or accounts only | Mixing plays and downloads inflated the claims |
| 2026-12-25 | GitHub and npm downloads never decide the size | Updates and bots are counted in them |
| 2026-12-25 | We never sum figures ourselves, even when each part is published | The method page promises no computed numbers |
## 2026-12-28: orange, and Korea on every app list

- The operator chose orange. `static/style.css` holds five accent values now: text on the orange fill is dark (`--on`), because white on it is too faint to read.
- The Korea and world buttons never go away. Google gives no installs by country, so every Korean app list uses ratings in the Korean App Store: `apps/rising-korea` (daily average from 50 ratings, the 7-day gain once five apps gained 3 or more) and `apps/new-korea`. An empty list keeps its page, unindexed.

## 2026-12-28: the maker is credited, by the name the maker chose to show

- The operator asked for it. `maker` holds a name only when the maker shows it on the product's own site, or when a store's developer name is a studio, brand or nickname; `makerSource` is that page, `makerUrl` the maker's own place linked from there. This replaces "no private makers' names" of 12-24.
- Left out: real names known only from the press, a store's legal seller name or a privacy officer line, anything that looks like a pupil, and every account name on a builder's address.
- `aiEvidence` stays what it was: the credit is not proof.

## 2026-12-28: sites known by an AI builder's address

- 73 Korean-list sites on chatgpt.site, lovable.app and base44.app were added after hand checks. Such an address is given out only by the builder, so it is the evidence, and the product's page says so (`aiEvidence.label`).
- It is weaker than a maker's word, and half of these sites leave the list within a month. So one enters the top list only from the top 100,000, or once it has been ranked in two months; until then it is in the new list only.
- `tag` / `tagEn`: fan-made products carry "팬이 만든 것" and a name tile, never the owner's artwork.
- Held: class pages on chatgpt.site (its terms bar sites aimed at children under 13), pages that ask a pupil for a school name, one that is moving to a new address, and a maker's own link page.
- `chatgpt.site` is a shared host: its world rank belongs to the platform.

## 2026-12-27: version 4, the chart is the home

- The operator chose the plain ranking table out of four clickable mockups, on white with another accent than orange. Blue is the first choice; the accent is four values at the top of `static/style.css` (plus the icon and `og.png`).
- `VIEWS` in build.py: section x (top, rising, new) x (Korea, world). A region without an honest source is left out: Google Play gives one worldwide number, so apps rising and new have no Korean list, and "top apps in Korea" is by ratings in the Korean App Store.
- Site "new" is the first month in the Korean ranks, said so on the page. It is not a release date.
- Videos have no rising list: gains from stored counts are derived data, which needs YouTube's approval. "Last 30 days" by today's public count is the new list, and shows only when three or more qualify.
- `ideas/` (구경) puts what a product does before its name, because the site exists to see what others make.
- What is stored each day and what guard.py watches did not change (`d.stored`). `/sites/` forwards to the top list.
- No list is called TOP 100 before it holds 100.

## 2026-12-27: every list counts from 1

- The operator read "top 50,000" as our own place. Our place is now the large numeral at the left of every row; the band is small and says "한국 상위 5만".
- Korean list: this month's band, then the band of each of the two months before, then the world rank. Equal records share a place, marked 공동. Straight numbers would have been alphabetical order for the last 22 rows.
- Category pages hold two lists, Korea and world, each from 1, because the two measures cannot be mixed in one order.
- This replaces "a category list shows no place" of 2026-12-26.

## 2026-12-27: a product for people of 18 or over is marked, not hidden

- The operator's choice. `adult: true` now means a grey `18세 이상` / `18+` tag beside the name everywhere, and one line on the product's page. It is back on the shelves and among the climbers.
- The random button still skips it: that button opens a site with no page of ours, and no mark, in between.
- Not the red circled 19: in Korea that belongs to media officially designated harmful to young people. Whether either product is designated was not checked.
- The mark follows the maker's own rule (both say 18 or over), not our opinion of the content.

## 2026-12-27: "rising" says which list and which month

- The rising chart is two lists, each with its own No. 1: Korea (monthly bands) first for Korean readers, the world list (daily) first in English. Before, one order mixed two measures. From this day the stored `sites` places mean the place inside the product's own list.
- A site that rose on both is listed under Korea only. A falling world rank does not remove a Korean rise: they measure different things, and sites would flicker in and out.
- Korean lists arrive about 40 days late, so the month before is printed by name, never as "last month".
- No "this week" block at the top of home: Tranco averages 30 days, so the same site would lead it for weeks.
- `adult: true` also keeps a product out of the climbers on the front page.
- `aka` holds other spellings for search. One-syllable Korean words match only at the start of a word.
- The Korean list may be 95 days old before it is hidden; the daily run reports it at 79.

## 2026-12-26: categories for ordinary people, and nothing left open by accident

- Four visible categories (games, fun, everyday life, tools) sit on top of the seven stored words, so old records did not change.
- Ranks on lists are rounded up ("within 150,000"); the exact place is on the product's own page.
- Lists never show store artwork: the stores allow it only on a page about that one app. A product without a picture gets a name tile.
- `adult: true` keeps a product off the home shelves and the random button, not off the site.
- A category list shows no place, no movement mark and no empty column for them.
- Pictures of hidden or closed products are not published: a rights claim may be about the picture.
- The daily reading has three slots, because GitHub drops scheduled runs. The first that runs uses the day up.
- New products are added automatically only after 15 hand-checked trial decisions with none wrong. Any wrong one, or a rule change, starts the count again.

## 2026-12-25: version 3, a reason to come back and no hands on it

- The name is AI 톱차트 / AI Top Charts, the address topcharts.dotconnects.kr. No Korean trademark contains 톱차트 (KIPRIS, 2026-12-25).
- `data/places.csv` keeps what each chart showed each day. It cannot be recomputed: new products bring old readings with them.
- Movement is shown only where a place means the same every day: world traffic, installs, ratings within one store.
- iPhone ratings are ranked per country store.
- The site is built and published by the workflow; `docs/` left git. `guard.py` compares the build with the live site, and a refusal leaves the last good site up.
- YouTube figures live only in the published pages, always from today, and the page hides them after 25 days. No growth, no history, no movement until YouTube approves.
- One question-and-answer block per product returned, dated, because it is the only long text a search can find.
- No in-page previews: 50 of 123 sites refuse framing. The product page leads to the next one instead.

## 2026-12-25: version 2, live charts instead of a record room

- Purpose: see at a glance what is famous or rising, and open it at once. Provenance moved one level down, to each product's page.
- Sites and apps are separate lists. A site is something usable in the browser; a landing page for an app is not. Products that are both appear in both, each with its own reading.
- Site ranks: Chrome UX Report (Korea, monthly bands) and Tranco (world, daily). They are ranks, so no visitor number is ever printed from them.
- App ranks: the install count inside each Google Play page. It is undocumented, so it is trusted only inside its public bucket and printed rounded down. iPhone apps are ranked by ratings, separately.
- "Rising downloads" shows the average per day since release, under that name, until five apps have a real 7-day gain. The build switches by itself.
- No active-user chart: no free source may be republished.
- New means released within 90 days by the earliest known date, never the domain registration date, which was wrong in both directions.
- Content (YouTube, Instagram, Threads) is unranked until YouTube access exists. YouTube numbers must never be committed: its policy caps storage at 30 days without approval.
- Dropped: story pages, record cards, badges, RSS, the visitor-register look and the old name. The name AI Top Charts is a proposal.

