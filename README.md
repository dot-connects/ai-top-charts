# AI Top Charts / AI 톱차트

Sites, apps and content made with AI, ranked by what is rising and what is popular.

- Korean: https://dot-connects.github.io/ai-top-charts/
- English: https://dot-connects.github.io/ai-top-charts/en/

## How it works

| File | Job |
|---|---|
| `data/services.json` | Products, with evidence that AI was used and published figures |
| `data/history.csv` | Daily readings: Google Play installs, App Store ratings, Tranco ranks, Chrome UX Report bands |
| `data/art.json`, `static/thumbs/` | Store icons and screens, and one picture per product |
| `data/content.json` | Videos, posts and accounts, with evidence |
| `collect.py` | Reads the sources. Runs daily |
| `rank.py` | Decides who is on which chart |
| `build.py`, `words.py`, `static/` | Pages in Korean and English, written to `docs/` |
| `refresh.py` | Weekly: published store figures, dead links, news to review |

```
python -m unittest discover tests
python collect.py --only tranco
python build.py
```

Standard library only. See `notes/ADDING.md` to add a product and `notes/DECISIONS.md` for the reasons behind the rules.

Sources: Chrome UX Report (CC BY 4.0) through the crux-top-lists mirrors, Tranco, Google Play, App Store.
