"""거르기 → 점수 매기기 → 종류가 겹치지 않게 줄 세우기.

화면에 나갈 문장은 만들지 않고 코드만 돌려준다(reasons, warnings). 번역은 화면이 한다.
"""
import math
import random

from .catalog import COMMON_ALLERGENS, CORE_ALLERGENS
from .dishes import DISHES, MOODS
from .models import HomeRequest, MoodPlacesRequest, MoodRequest, Place, RestaurantRequest
from .recipes import KNOWN_MAIN, RECIPES, normalize

FORBIDDEN_KINDS = {
    "none": set(),
    "vegan": {"meat", "pork", "fish", "shellfish", "egg", "dairy"},
    "vegetarian": {"meat", "pork", "fish", "shellfish"},
    "pescatarian": {"meat", "pork"},
    "halal": {"pork", "alcohol"},
}
MEAT_FOCUSED = {"chicken", "seafood"}


def diversify(scored: list[tuple[float, dict]], seen: dict[str, int] | None = None) -> list[dict]:
    """같은 종류가 이미 나왔을수록 뒤로 민다. 거절당한 종류가 연달아 나오지 않는 효과도 있다.

    seen을 넘기면 앞서 줄 세운 묶음에서 나온 종류까지 이어서 센다.
    """
    pool, seen, queue = list(scored), {} if seen is None else seen, []
    while pool:
        best = max(pool, key=lambda s: s[0] - 0.22 * seen.get(s[1]["cuisine"], 0))
        pool.remove(best)
        queue.append(best[1])
        cuisine = best[1]["cuisine"]
        seen[cuisine] = seen.get(cuisine, 0) + 1
    return queue


def diet_status(place: Place, diet: str) -> bool | None:
    """True: 가능 표시 있음, False: 부적합, None: 정보 없음."""
    if diet == "none":
        return True
    known = place.diets.get(diet)
    if known is None and diet in ("vegetarian", "pescatarian") and place.diets.get("vegan"):
        known = True
    if known is None and diet == "pescatarian":
        known = True if place.cuisine == "seafood" else place.diets.get("vegetarian") or None
    if known is None and diet in ("vegetarian", "vegan"):
        if place.cuisine in MEAT_FOCUSED or (diet == "vegan" and place.diets.get("vegetarian") is False):
            return False
    if known is None and diet == "pescatarian" and place.cuisine == "chicken":
        return False
    return known


def bayes(p: Place) -> float | None:
    """리뷰가 적은 식당의 평점은 평균(3.9) 쪽으로 당긴다."""
    if p.rating is None:
        return None
    return (p.rating * p.rating_count + 3.9 * 30) / (p.rating_count + 30)


def place_card(p: Place, req, fits: bool | None) -> dict:
    allergies = set(req.allergies)
    risky = sorted(allergies & COMMON_ALLERGENS.get(p.cuisine, set()))
    rating = bayes(p)
    reasons, warnings = [], []
    if p.distance_m <= 500:
        reasons.append("near")
    if rating is not None and rating >= 4.3:
        reasons.append("top_rated")
    if req.diet != "none" and fits:
        reasons.append("diet_ok")
    if req.taste.get(p.cuisine, 0) >= 0.4:
        reasons.append("taste")
    if fits is None:
        warnings.append({"code": "diet_unknown"})
    if risky:
        warnings.append({"code": "allergen_risk", "allergens": risky})
    if p.open_now is False:
        warnings.append({"code": "closed"})
    return {
        "kind": "restaurant", "id": p.id, "name": p.name, "cuisine": p.cuisine,
        "distance_m": p.distance_m, "address": p.address, "rating": p.rating,
        "rating_count": p.rating_count, "price": p.price, "open_now": p.open_now,
        "hours": p.hours, "maps_url": p.maps_url, "reasons": reasons, "warnings": warnings,
    }


def blocked(p: Place, req, fits: bool | None) -> bool:
    return (p.cuisine in req.excluded or fits is False or p.distance_m > req.radius_m
            or bool(set(req.allergies) & CORE_ALLERGENS.get(p.cuisine, set())))


def restaurant_queue(places: list[Place], req: RestaurantRequest, rng: random.Random) -> list[dict]:
    meal_is_now = (10 <= req.local_hour < 16) if req.meal == "lunch" else (16 <= req.local_hour < 23)
    scored = []
    for p in places:
        fits = diet_status(p, req.diet)
        if (blocked(p, req, fits) or p.serves.get(req.meal) is False
                or (meal_is_now and p.open_now is False)):
            continue
        rating = bayes(p)
        quality = 0.5 if rating is None else min(max((rating - 3) / 2, 0), 1)
        closeness = math.exp(-1.2 * p.distance_m / req.radius_m)
        card = place_card(p, req, fits)
        score = (0.40 * quality + 0.35 * closeness + (0.15 if fits else 0.0)
                 + (0.05 if p.open_now else 0.0) + 0.12 * rng.random()
                 + 0.15 * req.taste.get(p.cuisine, 0)
                 - (0.15 if any(w["code"] == "allergen_risk" for w in card["warnings"]) else 0.0)
                 - (0.10 if p.cuisine == "other" else 0.0))
        scored.append((score, card))
    return diversify(scored)


def home_queue(req: HomeRequest, rng: random.Random) -> tuple[list[dict], list[str]]:
    """(추천 큐, 레시피에 없는 재료)"""
    have = list(dict.fromkeys(normalize(i) for i in req.ingredients if i.strip()))
    unknown = [i for i in have if i not in KNOWN_MAIN]
    scored = []
    for r in RECIPES:
        matched = [i for i in r["main"] if i in have]
        if (not matched or r["cuisine"] in req.excluded
                or r["kinds"] & FORBIDDEN_KINDS[req.diet]
                or r["allergens"] & set(req.allergies)):
            continue
        missing = [i for i in r["main"] if i not in have]
        score = (0.55 * len(matched) / len(r["main"]) + 0.35 * len(matched) / len(have)
                 + (0.10 if req.meal in r["meals"] else 0.0) + 0.05 * rng.random()
                 + 0.10 * req.taste.get(r["cuisine"], 0))
        reasons = []
        if not missing:
            reasons.append("have_all")
        if r["minutes"] <= 15:
            reasons.append("quick")
        if req.taste.get(r["cuisine"], 0) >= 0.4:
            reasons.append("taste")
        warnings = []
        if req.diet == "halal" and "meat" in r["kinds"]:
            warnings.append({"code": "halal_meat"})
        scored.append((score, {
            "kind": "recipe", "id": r["id"], "cuisine": r["cuisine"], "minutes": r["minutes"],
            "matched": matched, "missing": missing, "pantry": r["pantry"],
            "reasons": reasons, "warnings": warnings,
        }))
    # 고른 재료가 많이 들어가는 메뉴가 항상 먼저. 종류 섞기는 일치 수가 같은 메뉴끼리만 한다.
    queue, seen = [], {}
    for count in sorted({len(item["matched"]) for _, item in scored}, reverse=True):
        queue += diversify([s for s in scored if len(s[1]["matched"]) == count], seen)
    return queue, unknown


def dish_allowed(d: dict, req) -> bool:
    return not (d["cuisine"] in req.excluded or d["kinds"] & FORBIDDEN_KINDS[req.diet]
                or d["allergens"] & set(req.allergies))


def mood_queue(req: MoodRequest, rng: random.Random) -> list[dict]:
    """기분(맛 가중치)과 "이 금액보다는 덜"이라는 상한으로 메뉴를 고른다."""
    target = min(req.ceiling - 1, 7) if req.ceiling < 8 else 7
    weights = MOODS[req.mood][0] if req.mood else {}
    scored = []
    for d in DISHES.values():
        if d["level"] > target or not dish_allowed(d, req):
            continue
        # 음수 가중치(예: 설렘의 smelly)는 감점. 나누는 값은 양수 가중치 합.
        affinity = sum(w for t, w in weights.items() if t in d["tags"]) / (sum(w for w in weights.values() if w > 0) or 1)
        closeness = max(0.0, 1 - (target - d["level"]) / 4)
        taste = req.taste.get(d["cuisine"], 0)
        if weights:
            score = 0.50 * affinity + 0.35 * closeness + 0.20 * taste + 0.08 * rng.random()
        else:
            score = 0.55 * (taste + 1) / 2 + 0.35 * closeness + 0.10 * rng.random()
        reasons = ["mood_match"] if affinity >= 0.5 else []
        if taste >= 0.4:
            reasons.append("taste")
        scored.append((score, {"kind": "dish", "id": d["id"], "cuisine": d["cuisine"],
                               "level": d["level"], "reasons": reasons}))
    return diversify(sorted(scored, key=lambda s: -s[0])[:12])[:8]


def dish_places(places: list[Place], req: MoodPlacesRequest, assume_match: bool) -> list[dict]:
    """메뉴를 파는 곳 중 평점이 좋은 순. 평점이 없으면 메뉴 이름이 맞고 가까운 순."""
    dish = DISHES[req.dish]
    scored = []
    for p in places:
        fits = diet_status(p, req.diet)
        name_hit = any(w.lower() in p.name.lower() for w in dish["words"])
        if blocked(p, req, fits) or p.open_now is False:
            continue
        if not (assume_match or name_hit or p.cuisine == dish["cuisine"]):
            continue
        rating = bayes(p)
        closeness = math.exp(-1.2 * p.distance_m / req.radius_m)
        quality = 0.5 if rating is None else min(max((rating - 3) / 2, 0), 1)
        score = 0.6 * quality + 0.25 * closeness + (0.45 if name_hit else 0.0)  # 메뉴가 확실한 곳이 먼저
        card = place_card(p, req, fits)
        if not (assume_match or name_hit):
            card["warnings"].append({"code": "menu_unsure"})
        scored.append((score, card))
    ranked = [c for _, c in sorted(scored, key=lambda s: -s[0])[:3]]
    if ranked:
        ranked[0]["badge"] = "top_rated" if ranked[0]["rating"] is not None else "best_match"
    return ranked
