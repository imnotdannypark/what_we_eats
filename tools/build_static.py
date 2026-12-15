"""서버 없이 돌아가는 웹 버전(GitHub Pages 등)을 dist/static 에 만든다.

    .venv/bin/python tools/build_static.py

web/ 화면 파일을 그대로 복사하고, api.js 자리에 web/static-api.js(브라우저 안에서 추천을 계산)를 넣는다.
추천에 필요한 데이터는 파이썬 원본에서 뽑아 data/*.json 으로 쓴다. 운영자 화면과 '근처에서 먹을 곳'은 빠진다.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.catalog import COMMON_ALLERGENS, CORE_ALLERGENS, FALLBACK_HINTS, NAME_HINTS, OSM_CUISINES  # noqa: E402
from app.dishes import DISHES, MOODS, PRICE_LADDERS  # noqa: E402
from app.i18n import INGREDIENT_NAMES, LANGS, RECIPE_TEXT, labels  # noqa: E402
from app.providers.demo import _ROWS, SAMPLE  # noqa: E402
from app.recipes import ALIASES, KNOWN_MAIN, NAME_INDEX, RECIPES, SUGGESTED  # noqa: E402

OUT = ROOT / "dist" / "static"
SKIP = {"api.js", "static-api.js", "admin.html", "admin.js"}


def sets(d: dict) -> dict:
    return {k: sorted(v) for k, v in d.items()}


def content(lang: str) -> dict:
    """서버의 GET /api/v1/content 와 같은 모양."""
    aliases = dict(ALIASES)
    for other in LANGS:
        aliases.update({"".join(v.lower().split()): k for k, v in INGREDIENT_NAMES[other].items()})
    text = RECIPE_TEXT.get(lang, {})
    return {
        "lang": lang, "source": "osm",
        "cuisines": labels("cuisines", lang), "diets": labels("diets", lang),
        "allergens": labels("allergens", lang), "ingredients": INGREDIENT_NAMES[lang], "aliases": aliases,
        "suggested_ingredients": SUGGESTED,
        "recipes": {r["id"]: text.get(r["name"], {"name": r["name"], "steps": r["steps"]}) for r in RECIPES},
        "dishes": {d["id"]: {"name": d["names"][lang], "cuisine": d["cuisine"], "level": d["level"]} for d in DISHES.values()},
        "moods": {m: evidence for m, (_, evidence) in MOODS.items()},
        "price_ladders": PRICE_LADDERS,
        "features": {"mood_places": False},
    }


def engine() -> dict:
    return {
        "recipes": [{k: r[k] for k in ("id", "cuisine", "minutes", "meals", "main", "pantry")}
                    | {"kinds": sorted(r["kinds"]), "allergens": sorted(r["allergens"])} for r in RECIPES],
        "known_main": sorted(KNOWN_MAIN), "aliases": ALIASES, "name_index": NAME_INDEX,
        "dishes": [{"id": d["id"], "cuisine": d["cuisine"], "level": d["level"], "tags": sorted(d["tags"]),
                    "kinds": sorted(d["kinds"]), "allergens": sorted(d["allergens"])} for d in DISHES.values()],
        "moods": {m: w for m, (w, _) in MOODS.items()},
        "core_allergens": sets(CORE_ALLERGENS), "common_allergens": sets(COMMON_ALLERGENS),
        "osm_cuisines": OSM_CUISINES, "name_hints": NAME_HINTS, "fallback_hints": FALLBACK_HINTS,
        "demo": {"rows": _ROWS, "sample": SAMPLE, "cuisines": {lang: labels("cuisines", lang) for lang in LANGS}},
    }


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "web", OUT, ignore=lambda d, names: [n for n in names if n in SKIP])
    shutil.copy(ROOT / "web" / "static-api.js", OUT / "api.js")
    (OUT / "data").mkdir()
    write = lambda name, obj: (OUT / "data" / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    write("engine.json", engine())
    for lang in LANGS:
        write(f"content.{lang}.json", content(lang))
    print("wrote", OUT.relative_to(ROOT), sorted(p.name for p in OUT.rglob("*") if p.is_file()))


if __name__ == "__main__":
    main()
