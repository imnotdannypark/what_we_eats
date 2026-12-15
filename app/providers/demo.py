"""위치 없이 화면 흐름을 확인하는 가짜 식당. 이름은 '샘플 + 종류'로 만든다."""
from ..i18n import labels
from ..models import Place

SAMPLE = {"ko": "샘플", "en": "Sample", "ja": "サンプル", "zh": "示例"}
_ROWS = [
    ("korean", 240, 4.4, {}), ("korean", 610, 4.1, {}), ("japanese", 480, 4.6, {}),
    ("japanese", 900, 4.2, {}), ("chinese", 350, 4.0, {}), ("chinese", 720, 4.5, {}),
    ("southeast_asian", 700, 4.5, {"vegetarian": True}),
    ("indian", 820, 4.3, {"vegetarian": True, "vegan": True, "halal": True}),
    ("italian", 560, 4.4, {"vegetarian": True}), ("pizza", 300, 4.1, {"vegetarian": True}),
    ("chicken", 420, 4.3, {}), ("burger", 190, 3.9, {}), ("mexican", 760, 4.5, {"vegetarian": True}),
    ("western", 980, 4.6, {"vegan": False}), ("mediterranean", 640, 4.2, {"halal": True, "vegetarian": True}),
    ("salad", 380, 4.3, {"vegan": True, "vegetarian": True}), ("seafood", 870, 4.4, {}),
]


class DemoProvider:
    source = "demo"

    async def search(self, lat, lng, radius_m, excluded, lang) -> list[Place]:
        names = labels("cuisines", lang)
        return [Place(id=f"demo-{i}", name=f"{SAMPLE[lang]} {names[c]} {i + 1}", cuisine=c, distance_m=d,
                      rating=r, rating_count=200, diets=diets)
                for i, (c, d, r, diets) in enumerate(_ROWS)]

    async def search_dish(self, lat, lng, radius_m, query, lang) -> list[Place]:
        return await self.search(lat, lng, radius_m, [], lang)
