"""OpenStreetMap. 키 없이 쓰는 개발용 기본값. 평점은 없다."""
import math
import time
from urllib.parse import quote

import httpx

from ..catalog import OSM_CUISINES, cuisine_of
from ..models import Place
from . import ProviderError, distance_m

OVERPASS = "https://overpass-api.de/api/interpreter"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "what-to-eat-dev/0.1"}
DIET_VALUES = {"yes": True, "only": True, "no": False}


def to_place(el: dict, lat: float, lng: float, lang: str = "ko") -> Place | None:
    tags = el.get("tags", {})
    name = tags.get(f"name:{lang}") or tags.get("name")
    point = el.get("center") or el
    if not name or "lat" not in point:
        return None
    raw = [c.strip().lower().replace(" ", "_") for c in tags.get("cuisine", "").split(";")]
    diets = {d: DIET_VALUES.get(tags.get(f"diet:{d}")) for d in ("vegan", "vegetarian", "halal")}
    if "vegan" in raw:
        diets["vegan"] = True
    if "vegetarian" in raw or diets["vegan"]:
        diets["vegetarian"] = True
    address = " ".join(filter(None, (tags.get("addr:housenumber"), tags.get("addr:street"))))
    target = f"{tags.get('name', name)} {address}".strip() if address else f"{tags.get('name', name)} {point['lat']},{point['lon']}"
    return Place(
        id=f"osm-{el['type']}-{el['id']}", name=name,
        cuisine=cuisine_of(f"{name} {tags.get('name', '')}", [OSM_CUISINES[c] for c in raw if c in OSM_CUISINES]),
        distance_m=distance_m(lat, lng, point["lat"], point["lon"]),
        address=address, hours=tags.get("opening_hours", ""), diets=diets,
        maps_url=f"https://www.google.com/maps/search/?api=1&query={quote(target)}",
    )


class OsmProvider:
    source = "osm"

    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.cache: dict[tuple, tuple[float, list[Place]]] = {}
        self.overpass_retry_at = 0.0

    async def search(self, lat: float, lng: float, radius_m: int, excluded: list[str], lang: str) -> list[Place]:
        key = (round(lat, 4), round(lng, 4), radius_m, lang)
        now = time.monotonic()
        if key in self.cache and now - self.cache[key][0] < 600:
            return self.cache[key][1]
        places = None
        if now >= self.overpass_retry_at:
            places = await self._overpass(lat, lng, radius_m, lang)
            if places is None:  # 붐빌 때는 5분 동안 예비 경로만 쓴다.
                self.overpass_retry_at = now + 300
        if places is None:
            places = await self._nominatim(lat, lng, radius_m, lang)
        if len(self.cache) >= 200:
            self.cache.clear()
        self.cache[key] = (now, places)
        return places

    async def _overpass(self, lat: float, lng: float, radius_m: int, lang: str) -> list[Place] | None:
        query = (f'[out:json][timeout:20];nwr["amenity"~"^(restaurant|fast_food)$"]["name"]'
                 f"(around:{radius_m},{lat},{lng});out center tags 400;")
        try:
            res = await self.client.post(OVERPASS, data={"data": query}, headers=HEADERS, timeout=8)
            res.raise_for_status()
            elements = res.json()["elements"]
        except (httpx.HTTPError, ValueError, KeyError):
            return None
        return [p for el in elements if (p := to_place(el, lat, lng, lang))]

    async def _nominatim(self, lat: float, lng: float, radius_m: int, lang: str, query: str = "restaurant") -> list[Place]:
        """예비 경로. 같은 OSM 데이터지만 한 번에 40곳까지만 준다."""
        dlat = radius_m / 111320
        dlng = dlat / max(math.cos(math.radians(lat)), 0.01)
        try:
            res = await self.client.get(NOMINATIM, headers=HEADERS, timeout=15, params={
                "q": query, "format": "jsonv2", "limit": 40, "bounded": 1,
                "viewbox": f"{lng - dlng},{lat + dlat},{lng + dlng},{lat - dlat}",
                "extratags": 1, "namedetails": 1, "addressdetails": 1, "accept-language": lang})
            res.raise_for_status()
            found = res.json()
        except (httpx.HTTPError, ValueError) as e:
            raise ProviderError("osm_busy") from e
        places = []
        for raw in found:
            if raw.get("type") not in ("restaurant", "fast_food"):
                continue
            addr = raw.get("address") or {}
            tags = {**(raw.get("extratags") or {}), **(raw.get("namedetails") or {}),
                    "addr:housenumber": addr.get("house_number"), "addr:street": addr.get("road")}
            place = to_place({"type": raw["osm_type"], "id": raw["osm_id"], "tags": tags,
                              "lat": float(raw["lat"]), "lon": float(raw["lon"])}, lat, lng, lang)
            if place:
                places.append(place)
        return places

    async def search_dish(self, lat, lng, radius_m, words, lang) -> list[Place]:
        """주변 식당 전체에, 메뉴 이름이 상호에 들어간 곳을 이름 검색으로 더한다(최대 2번)."""
        places = {p.id: p for p in await self.search(lat, lng, radius_m, [], lang)}
        for word in words[:2]:
            try:
                for p in await self._nominatim(lat, lng, radius_m, lang, query=word):
                    places.setdefault(p.id, p)
            except ProviderError:
                break
        return list(places.values())

    async def geocode(self, query: str, lang: str) -> dict | None:
        try:
            res = await self.client.get(NOMINATIM, headers=HEADERS, timeout=12, params={
                "q": query, "format": "jsonv2", "limit": 1, "accept-language": lang})
            res.raise_for_status()
            found = res.json()
        except (httpx.HTTPError, ValueError) as e:
            raise ProviderError("geocode_failed") from e
        if not found:
            return None
        return {"lat": float(found[0]["lat"]), "lng": float(found[0]["lon"]), "label": found[0]["display_name"]}
