"""Google Places API (New). 평점, 영업 여부, 점심/저녁 제공 여부까지 준다."""
import asyncio

import httpx

from ..catalog import GOOGLE_TYPES, cuisine_of
from ..models import Place
from . import ProviderError, distance_m

BASE = "https://places.googleapis.com/v1/places"
FIELDS = ",".join(f"places.{f}" for f in (
    "id", "displayName", "formattedAddress", "location", "primaryType", "types", "rating",
    "userRatingCount", "priceLevel", "currentOpeningHours.openNow", "googleMapsUri",
    "servesVegetarianFood", "servesLunch", "servesDinner"))
LANG_CODES = {"ko": "ko", "en": "en", "ja": "ja", "zh": "zh-CN"}
PRICES = {"PRICE_LEVEL_INEXPENSIVE": "$", "PRICE_LEVEL_MODERATE": "$$",
          "PRICE_LEVEL_EXPENSIVE": "$$$", "PRICE_LEVEL_VERY_EXPENSIVE": "$$$$"}


def to_place(raw: dict, lat: float, lng: float) -> Place:
    types = [raw.get("primaryType", ""), *raw.get("types", [])]
    name = raw["displayName"]["text"]
    vegan = "vegan_restaurant" in types or None
    return Place(
        id=raw["id"], name=name,
        cuisine=cuisine_of(name, [GOOGLE_TYPES[t] for t in types if t in GOOGLE_TYPES]),
        distance_m=distance_m(lat, lng, raw["location"]["latitude"], raw["location"]["longitude"]),
        address=raw.get("formattedAddress", ""), rating=raw.get("rating"),
        rating_count=raw.get("userRatingCount", 0), price=PRICES.get(raw.get("priceLevel"), ""),
        open_now=raw.get("currentOpeningHours", {}).get("openNow"),
        serves={"lunch": raw.get("servesLunch"), "dinner": raw.get("servesDinner")},
        diets={"vegan": vegan, "halal": "halal_restaurant" in types or None,
               "vegetarian": True if vegan or "vegetarian_restaurant" in types
               else raw.get("servesVegetarianFood")},
        maps_url=raw.get("googleMapsUri", ""),
    )


class GoogleProvider:
    source = "google"

    def __init__(self, client: httpx.AsyncClient, key: str):
        self.client, self.key = client, key

    async def _post(self, method: str, body: dict, fields: str) -> list[dict]:
        try:
            res = await self.client.post(f"{BASE}:{method}", json=body, timeout=12, headers={
                "X-Goog-Api-Key": self.key, "X-Goog-FieldMask": fields})
        except httpx.HTTPError as e:
            raise ProviderError("google_unreachable") from e
        if res.status_code in (400, 401, 403):
            raise ProviderError("google_denied")
        if res.status_code == 429:
            raise ProviderError("google_quota")
        if res.is_error:
            raise ProviderError("google_down")
        return res.json().get("places", [])

    async def search(self, lat: float, lng: float, radius_m: int, excluded: list[str], lang: str) -> list[Place]:
        # 한 번에 20곳까지만 주므로 인기순과 거리순을 합친다.
        body = {
            "includedTypes": ["restaurant"], "maxResultCount": 20, "languageCode": LANG_CODES[lang],
            "excludedPrimaryTypes": [t for t, c in GOOGLE_TYPES.items() if c in excluded],
            "locationRestriction": {"circle": {
                "center": {"latitude": lat, "longitude": lng}, "radius": radius_m}},
        }
        batches = await asyncio.gather(*(
            self._post("searchNearby", {**body, "rankPreference": rank}, FIELDS)
            for rank in ("POPULARITY", "DISTANCE")))
        unique = {raw["id"]: raw for batch in batches for raw in batch}
        return [to_place(raw, lat, lng) for raw in unique.values()]

    async def search_dish(self, lat: float, lng: float, radius_m: int, query: str, lang: str) -> list[Place]:
        """메뉴 이름으로 검색한다. 결과가 그 메뉴를 판다고 보고 match 처리한다."""
        found = await self._post("searchText", {
            "textQuery": query, "pageSize": 20, "languageCode": LANG_CODES[lang], "includedType": "restaurant",
            "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lng}, "radius": radius_m}},
        }, FIELDS)
        return [to_place(raw, lat, lng) for raw in found]

    async def geocode(self, query: str, lang: str) -> dict | None:
        found = await self._post("searchText", {"textQuery": query, "pageSize": 1, "languageCode": LANG_CODES[lang]},
                                 "places.formattedAddress,places.location")
        if not found:
            return None
        loc = found[0]["location"]
        return {"lat": loc["latitude"], "lng": loc["longitude"], "label": found[0]["formattedAddress"]}
