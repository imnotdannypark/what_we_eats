"""JSON API + 웹 화면. 웹과 Expo 앱은 같은 /api/v1 을 쓴다.

오류는 detail에 코드만 담는다(예: "osm_busy"). 문장은 화면이 언어에 맞게 만든다.
"""
import os
import random
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .dishes import DISHES, MOODS, PRICE_LADDERS
from .engine import dish_allowed, dish_places, home_queue, mood_queue, place_card, restaurant_queue
from .i18n import INGREDIENT_NAMES, LANGS, RECIPE_TEXT, labels
from .models import (GeocodeRequest, HomeRequest, Lang, MoodPlacesRequest, MoodRequest, PartnerIn, Place,
                     RestaurantRequest)
from .partners import Partners
from .providers import ProviderError, distance_m
from .providers.demo import DemoProvider
from .providers.google import GoogleProvider
from .providers.osm import OsmProvider
from .recipes import ALIASES, RECIPES, SUGGESTED

ROOT = Path(__file__).resolve().parent.parent
FIRST_BATCH, NEXT_BATCH = 3, 2
SESSION_TTL, MAX_SESSIONS = 3600, 1000


def load_env() -> None:
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_env()
sessions: dict[str, tuple[float, list[dict]]] = {}  # 서버 한 대 기준. 배포할 때는 Redis 등으로 교체.


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient() as client:
        key = os.environ.get("GOOGLE_MAPS_API_KEY")
        app.state.provider = GoogleProvider(client, key) if key else OsmProvider(client)
        app.state.partners = Partners(Path(os.environ.get("PARTNERS_DB", ROOT / "data" / "partners.db")))
        yield


app = FastAPI(title="What to eat API", lifespan=lifespan)
origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


def places_on() -> bool:
    """기분 추천의 '근처에서 먹을 곳'(평점 좋은 곳·운영자 인증·광고). 지금은 꺼 두고 코드만 살려 둔다.
    다시 켜려면 .env에 MOOD_PLACES=on."""
    return os.environ.get("MOOD_PLACES", "off").strip().lower() in ("1", "on", "true")


def fail(status: int, code: str):
    raise HTTPException(status, code)


def open_session(queue: list[dict], **extra) -> dict:
    now = time.monotonic()
    for sid in [s for s, (at, _) in sessions.items() if now - at > SESSION_TTL]:
        del sessions[sid]
    while len(sessions) >= MAX_SESSIONS:
        del sessions[next(iter(sessions))]
    sid = secrets.token_urlsafe(16)
    sessions[sid] = (now, queue[FIRST_BATCH:])
    return {"session_id": sid, "items": queue[:FIRST_BATCH],
            "remaining": max(len(queue) - FIRST_BATCH, 0), **extra}


async def provider_call(fn, *args):
    try:
        return await fn(*args)
    except ProviderError as e:
        fail(502, str(e))


# ---------- 공개 API ----------

@app.get("/api/v1/content")
async def content(lang: Lang = Query("ko")):
    """화면에 필요한 음식 데이터를 한 언어로. 언어를 바꾸면 이것만 다시 받는다."""
    names = INGREDIENT_NAMES[lang]
    recipe_text = RECIPE_TEXT.get(lang, {})
    aliases = {a: k for a, k in ALIASES.items()}
    for other in LANGS:
        aliases.update({"".join(v.lower().split()): k for k, v in INGREDIENT_NAMES[other].items()})
    return {
        "lang": lang, "source": app.state.provider.source,
        "cuisines": labels("cuisines", lang), "diets": labels("diets", lang),
        "allergens": labels("allergens", lang), "ingredients": names, "aliases": aliases,
        "suggested_ingredients": SUGGESTED,
        "recipes": {r["id"]: recipe_text.get(r["name"], {"name": r["name"], "steps": r["steps"]}) for r in RECIPES},
        "dishes": {d["id"]: {"name": d["names"][lang], "cuisine": d["cuisine"], "level": d["level"]}
                   for d in DISHES.values()},
        "moods": {m: evidence for m, (_, evidence) in MOODS.items()},
        "price_ladders": PRICE_LADDERS,
        "features": {"mood_places": places_on()},
    }


@app.post("/api/v1/geocode")
async def geocode(req: GeocodeRequest):
    found = await provider_call(app.state.provider.geocode, req.query, req.lang)
    if not found:
        fail(404, "place_not_found")
    return found


@app.post("/api/v1/recommendations/restaurants")
async def recommend_restaurants(req: RestaurantRequest):
    if not req.demo and (req.lat is None or req.lng is None):
        fail(422, "location_required")
    provider = DemoProvider() if req.demo else app.state.provider
    places = await provider_call(provider.search, req.lat, req.lng, req.radius_m, req.excluded, req.lang)
    return open_session(restaurant_queue(places, req, random.Random()), source=provider.source, found=len(places))


@app.post("/api/v1/recommendations/home")
async def recommend_home(req: HomeRequest):
    queue, unknown = home_queue(req, random.Random())
    return open_session(queue, source="recipes", unknown_ingredients=unknown)


@app.post("/api/v1/recommendations/{session_id}/next")
async def recommend_more(session_id: str):
    if session_id not in sessions or time.monotonic() - sessions[session_id][0] > SESSION_TTL:
        fail(404, "session_expired")
    at, queue = sessions[session_id]
    items = queue[:NEXT_BATCH]
    sessions[session_id] = (at, queue[NEXT_BATCH:])
    return {"session_id": session_id, "items": items, "remaining": len(queue) - len(items)}


@app.post("/api/v1/mood")
async def recommend_mood(req: MoodRequest):
    """기분과 상한 금액으로 고른 메뉴 후보. 첫 번째가 추천, 나머지는 '이건 아닌데요'용."""
    return {"items": mood_queue(req, random.Random())}


def partner_card(row: dict, req: MoodPlacesRequest) -> dict:
    p = Place(id=f"partner-{row['id']}", name=row["name"], cuisine=row["cuisine"],
              distance_m=distance_m(req.lat, req.lng, row["lat"], row["lng"]), address=row["address"],
              maps_url="https://www.google.com/maps/search/?api=1&query=" + quote(f"{row['name']} {row['address']}"))
    card = place_card(p, req, None if req.diet != "none" else True)
    card.update(badge=row["kind"], note=row["note"], website=row["url"])
    return card


@app.post("/api/v1/mood/places")
async def mood_places(req: MoodPlacesRequest):
    """메뉴를 먹을 곳: 평점 좋은 곳 최대 3곳 + 운영자 인증 최대 2곳 + 광고 최대 1곳(따로 표시)."""
    if not places_on():
        fail(404, "feature_off")
    if not req.demo and (req.lat is None or req.lng is None):
        fail(422, "location_required")
    dish = DISHES[req.dish]
    if not dish_allowed(dish, req):
        fail(422, "dish_not_allowed")
    provider = DemoProvider() if req.demo else app.state.provider
    # Google은 메뉴 이름으로 검색하고, 무료 지도는 상호에 들어갈 만한 검색어(words)로 찾는다
    query = dish["names"][req.lang] if provider.source == "google" else [w for w in dish["words"] if len(w) > 1]
    places = await provider_call(provider.search_dish, req.lat, req.lng, req.radius_m, query, req.lang)
    best = dish_places(places, req, assume_match=provider.source == "google")
    certified, ads = [], []
    if not req.demo:
        for row in app.state.partners.live(date.today().isoformat()):
            near = distance_m(req.lat, req.lng, row["lat"], row["lng"]) <= req.radius_m
            fits = row["cuisine"] == dish["cuisine"] and row["dish"] in ("", req.dish)
            if near and fits and row["cuisine"] not in req.excluded:
                (certified if row["kind"] == "certified" else ads).append(partner_card(row, req))
    certified.sort(key=lambda c: c["distance_m"])
    return {"source": provider.source, "places": best, "certified": certified[:2],
            "ad": random.choice(ads) if ads else None,
            "search_url": "https://www.google.com/maps/search/?api=1&query=" + quote(dish["names"][req.lang])}


# ---------- 관리자 API ----------

def admin(authorization: str = Header("")) -> None:
    token = os.environ.get("ADMIN_TOKEN", "")
    if not token:
        fail(503, "admin_disabled")
    if not secrets.compare_digest(authorization.removeprefix("Bearer ").encode(), token.encode()):
        fail(401, "admin_denied")


@app.get("/api/v1/admin/partners", dependencies=[Depends(admin)])
async def list_partners():
    return {"items": app.state.partners.all()}


@app.post("/api/v1/admin/partners", dependencies=[Depends(admin)])
async def add_partner(body: PartnerIn):
    found = await provider_call(app.state.provider.geocode, body.address, "ko")
    if not found:
        fail(404, "place_not_found")
    row = {**body.model_dump(mode="json"), "lat": found["lat"], "lng": found["lng"], "active": 1}
    return app.state.partners.add(row)


@app.patch("/api/v1/admin/partners/{pid}", dependencies=[Depends(admin)])
async def toggle_partner(pid: int, active: bool = Query()):
    row = app.state.partners.set_active(pid, active)
    if not row:
        fail(404, "partner_not_found")
    return row


@app.delete("/api/v1/admin/partners/{pid}", dependencies=[Depends(admin)])
async def delete_partner(pid: int):
    if not app.state.partners.delete(pid):
        fail(404, "partner_not_found")
    return {"ok": True}


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
