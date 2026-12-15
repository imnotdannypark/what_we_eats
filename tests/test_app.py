import json
import random
import re
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.catalog import CUISINES
from app.dishes import DISHES, MOODS, PRICE_LADDERS
from app.engine import FORBIDDEN_KINDS, diet_status, dish_places, home_queue, mood_queue, restaurant_queue
from app.i18n import INGREDIENT_NAMES, LABELS, LANGS, RECIPE_TEXT
from app.models import HomeRequest, MoodPlacesRequest, MoodRequest, Place, RestaurantRequest
from app.providers.google import GoogleProvider
from app.providers.osm import OsmProvider, to_place
from app.recipes import ALIASES, INGREDIENTS, KNOWN_MAIN, RECIPES, SUGGESTED, normalize

WEB = Path(__file__).resolve().parent.parent / "web"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PARTNERS_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("ADMIN_TOKEN", "test-token")
    monkeypatch.setenv("MOOD_PLACES", "on")
    with TestClient(main.app) as c:
        yield c


def queue(places, **kw):
    req = RestaurantRequest(**{"meal": "lunch", "lat": 0, "lng": 0, **kw})
    return restaurant_queue(places, req, random.Random(1))


# ---------- 식당 ----------

def test_three_then_two_without_repeats(client):
    r = client.post("/api/v1/recommendations/restaurants", json={"meal": "lunch", "demo": True}).json()
    assert len(r["items"]) == 3
    assert len({i["cuisine"] for i in r["items"]}) == 3
    seen, remaining = [i["id"] for i in r["items"]], r["remaining"]
    while remaining:
        n = client.post(f"/api/v1/recommendations/{r['session_id']}/next").json()
        assert len(n["items"]) == min(2, remaining)
        seen += [i["id"] for i in n["items"]]
        remaining = n["remaining"]
    assert len(seen) == len(set(seen)) == 17


def test_errors_are_codes(client):
    r = client.post("/api/v1/recommendations/restaurants", json={"meal": "lunch"})
    assert (r.status_code, r.json()["detail"]) == (422, "location_required")
    assert client.post("/api/v1/recommendations/nope/next").json()["detail"] == "session_expired"
    two = {"meal": "lunch", "ingredients": ["달걀", "밥"]}
    assert client.post("/api/v1/recommendations/home", json=two).status_code == 422


def test_restaurant_filters():
    places = [Place("p", "p", "pizza", 100), Place("k", "k", "korean", 100), Place("far", "f", "korean", 9000),
              Place("closed", "c", "indian", 100, open_now=False)]
    assert [i["id"] for i in queue(places, excluded=["pizza"])] == ["k"]
    assert "p" not in [i["id"] for i in queue(places, allergies=["milk"])]
    later = queue(places, meal="dinner", local_hour=12)
    assert any(i["id"] == "closed" and {"code": "closed"} in i["warnings"] for i in later)


def test_taste_lifts_favourite_cuisine():
    places = [Place(str(i), str(i), c, 300) for i, c in enumerate(["korean", "japanese", "mexican"] * 5)]
    wins = sum(queue(places, taste={"mexican": 1.0, "korean": -1.0})[0]["cuisine"] == "mexican" for _ in range(20))
    assert wins == 20


def test_diet_status():
    assert diet_status(Place("1", "", "chicken", 1), "vegan") is False
    assert diet_status(Place("1", "", "korean", 1), "vegan") is None
    assert diet_status(Place("1", "", "korean", 1, diets={"vegetarian": False}), "vegan") is False
    assert diet_status(Place("1", "", "korean", 1, diets={"vegan": True}), "vegetarian") is True


# ---------- 집밥 ----------

@pytest.mark.parametrize("diet", FORBIDDEN_KINDS)
def test_recipes_respect_diet_and_allergy(diet):
    by_id = {r["id"]: r for r in RECIPES}
    req = HomeRequest(meal="dinner", diet=diet, allergies=["soy"], ingredients=["토마토", "버섯", "마늘", "감자", "두부"])
    items, _ = home_queue(req, random.Random(1))
    assert len(items) >= 3
    for i in items:
        assert not by_id[i["id"]]["kinds"] & FORBIDDEN_KINDS[diet]
        assert "soy" not in by_id[i["id"]]["allergens"]


def test_home_ranks_best_match_and_reports_unknown():
    req = HomeRequest(meal="lunch", ingredients=["계란", "찬밥", "kimchi", "대파", "두리안"])
    items, unknown = home_queue(req, random.Random(1))
    assert len(items[0]["matched"]) == 4
    assert unknown == ["두리안"]


@pytest.mark.parametrize("seed", range(20))
def test_home_shows_most_matched_first(seed):
    rng = random.Random(seed)
    req = HomeRequest(meal="dinner", ingredients=rng.sample(SUGGESTED, 5))
    counts = [len(i["matched"]) for i in home_queue(req, rng)[0]]
    assert counts == sorted(counts, reverse=True)


def test_ingredients_typed_in_any_language():
    assert [normalize(x) for x in ("Eggs", "たまご", "卵", "鸡蛋", "Onions", "Canned tuna")] == \
        ["달걀", "달걀", "달걀", "달걀", "양파", "참치캔"]


def test_recipe_data_is_consistent():
    names = [r["name"] for r in RECIPES]
    assert len(names) == len(set(names))
    assert all(r["cuisine"] in CUISINES and len(r["steps"]) == 3 for r in RECIPES)
    assert set(ALIASES.values()) | set(SUGGESTED) <= KNOWN_MAIN | {"버터"}


# ---------- 번역 ----------

def test_every_recipe_and_ingredient_is_translated():
    for lang in LANGS:
        assert set(INGREDIENT_NAMES[lang]) == set(INGREDIENTS), lang
    for lang in LANGS[1:]:
        assert set(RECIPE_TEXT[lang]) == set(names := [r["name"] for r in RECIPES]), lang
        assert all(len(RECIPE_TEXT[lang][n]["steps"]) == 3 for n in names)
    for kind in LABELS.values():
        assert all(len(v) == 4 and all(v) for v in kind.values())
    assert all(set(d["names"]) == set(LANGS) and all(d["names"].values()) for d in DISHES.values())


def test_locale_files_match_and_cover_code():
    files = {lang: json.loads((WEB / "locales" / f"{lang}.json").read_text()) for lang in LANGS}
    keys = set(files["ko"])
    for lang, data in files.items():
        assert set(data) == keys, lang
        for k, v in data.items():  # 자리표시자({price} 등)가 언어마다 같아야 한다
            assert set(re.findall(r"\{\w+\}", v)) == set(re.findall(r"\{\w+\}", files["ko"][k])), (lang, k)
    code = (WEB / "app.js").read_text() + (WEB / "index.html").read_text()
    used = set(re.findall(r'\bt\("([\w.]+)"', code)) | set(re.findall(r'data-i18n(?:-ph|-label)?="([\w.]+)"', code))
    assert used <= keys
    for m in MOODS:
        assert {f"mood.{m}.{f}" for f in ("label", "sentence", "over", "light", "heavy", "why")} <= keys
    for code_ in ("osm_busy", "geocode_failed", "place_not_found", "location_required", "session_expired",
                  "google_denied", "google_quota", "google_down", "google_unreachable", "dish_not_allowed"):
        assert f"err.{code_}" in keys


@pytest.mark.parametrize("lang", LANGS)
def test_content_endpoint(client, lang):
    c = client.get(f"/api/v1/content?lang={lang}").json()
    assert len(c["recipes"]) == len(RECIPES) and len(c["dishes"]) == len(DISHES)
    assert c["aliases"]["eggs".rstrip("s")] == "달걀" and c["aliases"]["卵"] == "달걀"
    assert c["price_ladders"] == PRICE_LADDERS


# ---------- 기분 ----------

def test_angry_under_20000_is_a_15000_spicy_dish():
    """사용자 예시: 화가 나는데 2만원보다는 덜 → 1만 5천원짜리 매운 메뉴(마라탕류)."""
    for seed in range(30):
        top = mood_queue(MoodRequest(mood="angry", ceiling=5), random.Random(seed))[0]
        assert PRICE_LADDERS["KRW"][DISHES[top["id"]]["level"]] == 15000
        assert "spicy" in DISHES[top["id"]]["tags"]


@pytest.mark.parametrize("ceiling", range(1, 9))
@pytest.mark.parametrize("diet", FORBIDDEN_KINDS)
def test_mood_never_breaks_price_diet_or_allergy(ceiling, diet):
    req = MoodRequest(mood="tired", ceiling=ceiling, diet=diet, allergies=["wheat"])
    items = mood_queue(req, random.Random(ceiling))
    assert items, (ceiling, diet)
    for i in items:
        d = DISHES[i["id"]]
        assert d["level"] <= min(ceiling - 1, 7)
        assert not d["kinds"] & FORBIDDEN_KINDS[diet] and "wheat" not in d["allergens"]


def test_mood_tags_follow_research():
    tops = {m: {t for i in mood_queue(MoodRequest(mood=m, ceiling=8), random.Random(1))[:3] for t in DISHES[i["id"]]["tags"]}
            for m in ("tired", "lonely", "bored")}
    assert "rich" in tops["tired"] and "comfort" in tops["lonely"] and "exciting" in tops["bored"]


@pytest.mark.parametrize("ceiling", [3, 5, 8])
def test_new_moods_pick_their_kind_of_food(ceiling):
    top = lambda m: DISHES[mood_queue(MoodRequest(mood=m, ceiling=ceiling), random.Random(ceiling))[0]["id"]]["tags"]
    assert "soup" in top("hangover")
    assert "easy" in top("lazy")
    assert "date" in top("excited") and "smelly" not in top("excited")
    assert top("proud") & {"rich", "sweet", "exciting"}


def test_excited_never_leads_with_smelly_food():
    for seed in range(30):
        for c in range(2, 9):
            first = mood_queue(MoodRequest(mood="excited", ceiling=c), random.Random(seed))[0]
            assert "smelly" not in DISHES[first["id"]]["tags"]


def test_every_mood_has_dishes_at_every_price():
    assert len(MOODS) == 10
    for m in MOODS:
        for c in range(1, 9):
            assert mood_queue(MoodRequest(mood=m, ceiling=c), random.Random(0)), (m, c)


def test_taste_only_mode_follows_history():
    items = mood_queue(MoodRequest(ceiling=8, taste={"japanese": 1.0}), random.Random(3))
    assert items[0]["cuisine"] == "japanese"


def test_dish_places_prefers_menu_name_and_rating():
    places = [Place("a", "Lucky Mala House", "chinese", 900), Place("b", "Golden Dragon", "chinese", 100, rating=4.8, rating_count=500),
              Place("c", "Pizza Hut", "pizza", 50), Place("d", "Mala Express", "chinese", 300, open_now=False)]
    req = MoodPlacesRequest(dish="malatang", lat=0, lng=0)
    ranked = dish_places(places, req, assume_match=False)
    assert [p["id"] for p in ranked] == ["a", "b"]
    assert ranked[0]["badge"] == "best_match"
    assert {"code": "menu_unsure"} in ranked[1]["warnings"]


def test_mood_endpoints(client):
    items = client.post("/api/v1/mood", json={"mood": "lonely", "ceiling": 3, "lang": "ja"}).json()["items"]
    assert items and all(DISHES[i["id"]]["level"] <= 2 for i in items)
    r = client.post("/api/v1/mood/places", json={"dish": items[0]["id"], "demo": True, "lang": "en"}).json()
    assert r["places"] and r["ad"] is None and r["places"][0]["name"].startswith("Sample")
    bad = client.post("/api/v1/mood/places", json={"dish": "steak", "diet": "vegan", "demo": True})
    assert bad.json()["detail"] == "dish_not_allowed"


def test_places_feature_can_be_switched_off(client, monkeypatch):
    monkeypatch.setenv("MOOD_PLACES", "off")
    assert client.get("/api/v1/content?lang=ko").json()["features"] == {"mood_places": False}
    r = client.post("/api/v1/mood/places", json={"dish": "malatang", "demo": True})
    assert (r.status_code, r.json()["detail"]) == (404, "feature_off")
    assert client.post("/api/v1/mood", json={"mood": "angry", "ceiling": 5}).json()["items"]


# ---------- 운영자 인증·광고 ----------

def test_admin_requires_token(client, monkeypatch):
    assert client.get("/api/v1/admin/partners").status_code == 401
    assert client.get("/api/v1/admin/partners", headers={"Authorization": "Bearer nope"}).status_code == 401
    monkeypatch.delenv("ADMIN_TOKEN")
    assert client.get("/api/v1/admin/partners").json()["detail"] == "admin_disabled"


def test_partners_show_only_when_near_matching_and_live(client, monkeypatch):
    spots = {"서울 A": (37.5, 127.0), "서울 B": (37.5, 127.001), "부산": (35.1, 129.0)}

    async def fake_geocode(query, lang):
        return {"lat": spots[query][0], "lng": spots[query][1], "label": query}

    async def no_places(*args):
        return []

    monkeypatch.setattr(main.app.state.provider, "geocode", fake_geocode)
    monkeypatch.setattr(main.app.state.provider, "search_dish", no_places)
    auth = {"Authorization": "Bearer test-token"}
    add = lambda **kw: client.post("/api/v1/admin/partners", headers=auth, json={"cuisine": "chinese", **kw}).json()
    cert = add(kind="certified", name="인증 마라", dish="malatang", address="서울 A")
    ad = add(kind="ad", name="광고 중식", address="서울 B", url="https://example.com")
    add(kind="ad", name="먼 곳", address="부산")
    add(kind="ad", name="끝난 광고", address="서울 B", ends_on="2000-01-01")
    add(kind="certified", name="다른 메뉴", dish="jjamppong", address="서울 A")
    assert client.post("/api/v1/admin/partners", headers=auth,
                       json={"kind": "ad", "name": "x", "cuisine": "chinese", "address": "서울 A", "url": "javascript:alert(1)"}).status_code == 422

    body = {"dish": "malatang", "lat": 37.5, "lng": 127.0, "radius_m": 1000}
    r = client.post("/api/v1/mood/places", json=body).json()
    assert [c["name"] for c in r["certified"]] == ["인증 마라"] and r["certified"][0]["badge"] == "certified"
    assert r["ad"]["name"] == "광고 중식" and r["ad"]["badge"] == "ad"
    assert client.post("/api/v1/mood/places", json={**body, "excluded": ["chinese"]}).json()["detail"] == "dish_not_allowed"

    client.patch(f"/api/v1/admin/partners/{ad['id']}?active=false", headers=auth)
    assert client.post("/api/v1/mood/places", json=body).json()["ad"] is None
    assert client.delete(f"/api/v1/admin/partners/{cert['id']}", headers=auth).json() == {"ok": True}
    assert client.post("/api/v1/mood/places", json=body).json()["certified"] == []


# ---------- 지도 데이터 ----------

def test_osm_mapping():
    el = {"type": "node", "id": 1, "lat": 1.0, "lon": 1.0,
          "tags": {"name": "A", "name:ja": "エー", "cuisine": "thai;vegan", "diet:halal": "no"}}
    p = to_place(el, 1.0, 1.0, "ja")
    assert (p.name, p.cuisine, p.diets["vegan"], p.diets["halal"]) == ("エー", "southeast_asian", True, False)
    assert to_place({"type": "way", "id": 2, "tags": {}}, 1, 1) is None


@pytest.mark.anyio
async def test_google_request_and_mapping():
    sent = []

    def handler(request):
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"places": [{
            "id": "g1", "displayName": {"text": "Seoul BBQ"}, "location": {"latitude": 1, "longitude": 1},
            "primaryType": "korean_restaurant", "types": ["restaurant"], "rating": 4.5, "userRatingCount": 90,
            "currentOpeningHours": {"openNow": True}, "servesLunch": False}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        g = GoogleProvider(c, "test")
        places = await g.search(1, 1, 1000, ["pizza"], "zh")
        await g.search_dish(1, 1, 1000, "麻辣烫", "zh")
    assert len(places) == 1 and places[0].cuisine == "korean" and places[0].open_now
    assert sent[0][1]["excludedPrimaryTypes"] == ["pizza_restaurant"] and sent[0][1]["languageCode"] == "zh-CN"
    assert sent[-1][0].endswith(":searchText") and sent[-1][1]["textQuery"] == "麻辣烫"
    assert queue(places) == []


@pytest.mark.anyio
async def test_osm_falls_back_when_overpass_is_busy():
    calls = []

    def handler(request):
        calls.append(request.url.host)
        if "overpass" in request.url.host:
            return httpx.Response(502)
        return httpx.Response(200, json=[{
            "osm_type": "node", "osm_id": 5, "lat": "1.001", "lon": "1.0", "type": "restaurant",
            "extratags": {"cuisine": "korean"}, "namedetails": {"name": "Mapo"}, "address": {"road": "Main St"}}])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        provider = OsmProvider(c)
        first = await provider.search(1, 1, 1000, [], "en")
        await provider.search(2, 2, 1000, [], "en")
    assert (first[0].name, first[0].cuisine, first[0].address) == ("Mapo", "korean", "Main St")
    assert sum("overpass" in h for h in calls) == 1


@pytest.fixture
def anyio_backend():
    return "asyncio"
