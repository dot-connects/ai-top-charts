# 왔다감 / Were Here

AI로 만든 사이트, 앱, 게임을 공개된 이용 규모로 정리합니다. 숫자마다 출처와 기준 시점이 있습니다.
How many people used it? Sites, apps and games built with AI, sorted by published usage figures, each with a source and a date.

- 한국어: https://dot-connects.github.io/watdagam/
- English: https://dot-connects.github.io/watdagam/en/

## How it works

| File | Job |
|---|---|
| `data/services.json` | The records. The only file to edit when adding a service |
| `core.py` | Rules: what may be published, size groups, rankings |
| `words.py` | All copy, Korean and English |
| `build.py`, `og.py` | Write the site and share images into `docs/` |
| `notes/ADDING.md` | How to add or change a record |
| `refresh.py` | Weekly store figures, link checks, news to review |

```
pip install pillow
python -m unittest discover tests
python build.py
```

The build stops if any figure lacks a source, a date or a link showing AI built the product.
Fonts in `assets/fonts` are under the SIL Open Font License.
