# AI Top Charts / AI 톱차트

Sites, apps and content made with AI, ranked by what is rising and what is popular.

- Korean: https://topcharts.dotconnects.kr/
- English: https://topcharts.dotconnects.kr/en/

## How it works

| File | Job |
|---|---|
| `data/services.json` | Products, with evidence that AI was used |
| `data/history.csv` | Daily readings: Google Play installs, App Store ratings, Tranco ranks, Chrome UX Report bands |
| `data/places.csv` | What each chart showed on each day |
| `data/content.json` | Videos, posts and accounts, with evidence. No figures: YouTube's are read at build time and never stored |
| `collect.py` | Reads the sources |
| `rank.py`, `charts.py` | Who is on which chart, movement and events |
| `youtube.py` | Today's public YouTube figures |
| `build.py`, `words.py`, `static/` | Pages in Korean and English, written to `docs/`, which git ignores |
| `guard.py` | Refuses to publish when the new site looks broken next to the live one |
| `.github/workflows/daily.yml` | Runs all of it every morning and on every push |

```
python -m unittest discover tests
python collect.py --only tranco
python build.py
```

Standard library only. See `notes/ADDING.md` to add a product and `notes/DECISIONS.md` for the reasons behind the rules.

Sources: Chrome UX Report (CC BY 4.0) through the crux-top-lists mirrors, Tranco, Google Play, App Store.
