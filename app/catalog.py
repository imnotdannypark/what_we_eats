"""음식 종류, 식단, 알러지 기준표. 화면과 추천 로직이 함께 사용한다."""

CUISINES = {
    "korean": "한식", "japanese": "일식", "chinese": "중식",
    "southeast_asian": "동남아", "indian": "인도", "italian": "이탈리안",
    "pizza": "피자", "chicken": "치킨", "burger": "버거·샌드위치",
    "mexican": "멕시칸", "western": "양식·스테이크", "seafood": "해산물",
    "mediterranean": "지중해·중동", "salad": "샐러드·채식", "other": "기타",
}

DIETS = {
    "none": "제한 없음", "vegetarian": "베지테리언", "vegan": "비건",
    "pescatarian": "페스코", "halal": "할랄",
}

ALLERGENS = {
    "egg": "달걀", "milk": "우유", "wheat": "밀", "soy": "대두",
    "peanut": "땅콩", "treenut": "견과류", "fish": "생선",
    "shellfish": "갑각류·조개", "sesame": "참깨",
}

# 해당 알레르겐을 빼면 먹을 것이 거의 없는 식당 → 제외
CORE_ALLERGENS = {
    "pizza": {"milk", "wheat"}, "burger": {"wheat"}, "seafood": {"fish", "shellfish"},
}
# 자주 쓰지만 피할 수도 있는 식당 → 감점하고 경고
COMMON_ALLERGENS = {
    "korean": {"soy", "wheat", "sesame", "fish", "shellfish"},
    "japanese": {"soy", "wheat", "fish", "shellfish", "egg", "sesame"},
    "chinese": {"soy", "wheat", "sesame", "shellfish", "peanut", "egg"},
    "southeast_asian": {"peanut", "fish", "shellfish", "soy", "egg"},
    "indian": {"milk", "treenut", "wheat"},
    "italian": {"wheat", "milk", "egg"},
    "chicken": {"wheat", "egg", "milk", "soy"},
    "burger": {"milk", "egg", "sesame"},
    "mexican": {"milk", "wheat"},
    "western": {"milk", "wheat", "egg"},
    "mediterranean": {"sesame", "wheat", "milk"},
    "salad": {"treenut", "milk"},
}

GOOGLE_TYPES = {
    "korean_restaurant": "korean",
    "japanese_restaurant": "japanese", "sushi_restaurant": "japanese", "ramen_restaurant": "japanese",
    "chinese_restaurant": "chinese",
    "thai_restaurant": "southeast_asian", "vietnamese_restaurant": "southeast_asian",
    "indonesian_restaurant": "southeast_asian",
    "indian_restaurant": "indian", "italian_restaurant": "italian", "pizza_restaurant": "pizza",
    "hamburger_restaurant": "burger", "sandwich_shop": "burger",
    "mexican_restaurant": "mexican",
    "american_restaurant": "western", "french_restaurant": "western",
    "steak_house": "western", "barbecue_restaurant": "western",
    "seafood_restaurant": "seafood",
    "mediterranean_restaurant": "mediterranean", "middle_eastern_restaurant": "mediterranean",
    "greek_restaurant": "mediterranean", "turkish_restaurant": "mediterranean",
    "lebanese_restaurant": "mediterranean",
    "vegan_restaurant": "salad", "vegetarian_restaurant": "salad",
}

OSM_CUISINES = {
    "korean": "korean", "japanese": "japanese", "sushi": "japanese", "ramen": "japanese", "udon": "japanese",
    "chinese": "chinese", "dim_sum": "chinese", "szechuan": "chinese", "cantonese": "chinese",
    "thai": "southeast_asian", "vietnamese": "southeast_asian", "indonesian": "southeast_asian",
    "malaysian": "southeast_asian", "filipino": "southeast_asian", "lao": "southeast_asian",
    "indian": "indian", "nepalese": "indian", "pakistani": "indian",
    "italian": "italian", "pasta": "italian", "pizza": "pizza",
    "chicken": "chicken", "fried_chicken": "chicken", "wings": "chicken",
    "burger": "burger", "sandwich": "burger", "sub": "burger", "bagel": "burger",
    "mexican": "mexican", "tex-mex": "mexican", "burrito": "mexican", "tacos": "mexican",
    "american": "western", "french": "western", "steak_house": "western", "steak": "western",
    "barbecue": "western", "diner": "western",
    "seafood": "seafood", "fish": "seafood", "fish_and_chips": "seafood",
    "mediterranean": "mediterranean", "greek": "mediterranean", "turkish": "mediterranean",
    "kebab": "mediterranean", "lebanese": "mediterranean", "middle_eastern": "mediterranean",
    "falafel": "mediterranean", "arab": "mediterranean",
    "salad": "salad", "vegan": "salad", "vegetarian": "salad",
}

# 지도 분류에는 없거나 자주 틀리는 종류는 상호로 보정한다.
NAME_HINTS = (
    ("pizza", ("pizza", "피자")),
    ("chicken", ("chicken", "치킨", "통닭", "wings")),
    ("burger", ("burger", "버거", "샌드위치")),
)


# 지도에 종류가 아예 없을 때만 쓰는 상호 힌트
FALLBACK_HINTS = (
    ("korean", ("korean", "seoul", "한식", "국밥", "김밥", "갈비")),
    ("japanese", ("sushi", "ramen", "izakaya", "초밥", "스시", "라멘")),
    ("chinese", ("chinese", "dim sum", "szechuan", "dumpling", "중화", "반점")),
    ("southeast_asian", ("thai", "pho ", "vietnam", "쌀국수")),
    ("indian", ("indian", "tandoor", "curry")),
    ("italian", ("trattoria", "tranttoria", "ristorante", "osteria", "italian", "파스타")),
    ("mexican", ("taco", "taqueria", "burrito", "mexican", "타코")),
    ("burger", ("sandwich", "deli")),
    ("western", ("steak", "diner", "grille", "스테이크")),
    ("seafood", ("seafood", "oyster", "lobster", "crab", "횟집")),
    ("mediterranean", ("kebab", "falafel", "greek", "halal")),
    ("salad", ("salad", "vegan", "샐러드")),
)


def cuisine_of(name: str, mapped: list[str]) -> str:
    lowered = name.lower()
    for cuisine, words in NAME_HINTS:
        if any(w in lowered for w in words):
            return cuisine
    if mapped:
        return mapped[0]
    return next((c for c, words in FALLBACK_HINTS if any(w in lowered for w in words)), "other")
