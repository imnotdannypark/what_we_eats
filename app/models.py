from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator

from .catalog import ALLERGENS, CUISINES
from .dishes import DISHES, MOODS

Lang = Literal["ko", "en", "ja", "zh"]
Diet = Literal["none", "vegetarian", "vegan", "pescatarian", "halal"]
Allergen = Literal[tuple(ALLERGENS)]
Cuisine = Literal[tuple(CUISINES)]
Mood = Literal[tuple(MOODS)]
DishId = Literal[tuple(DISHES)]


@dataclass
class Place:
    """어느 지도 API에서 왔든 추천 로직은 이 형태만 본다."""
    id: str
    name: str
    cuisine: str
    distance_m: int
    address: str = ""
    rating: float | None = None
    rating_count: int = 0
    price: str = ""
    open_now: bool | None = None
    hours: str = ""
    serves: dict[str, bool | None] = field(default_factory=dict)  # lunch / dinner
    diets: dict[str, bool | None] = field(default_factory=dict)
    maps_url: str = ""


class Profile(BaseModel):
    """모든 추천 요청에 붙는 사용자 설정. taste는 기기에 쌓인 선택 기록으로 계산한 -1~1 점수."""
    lang: Lang = "ko"
    diet: Diet = "none"
    allergies: list[Allergen] = []
    excluded: list[Cuisine] = []
    taste: dict[Cuisine, float] = {}

    @field_validator("taste")
    @classmethod
    def clamp(cls, v: dict[str, float]) -> dict[str, float]:
        return {k: max(-1.0, min(1.0, x)) for k, x in v.items()}


class Location(BaseModel):
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    radius_m: int = Field(1500, ge=200, le=10000)
    local_hour: int = Field(12, ge=0, le=23)
    demo: bool = False


class Preferences(Profile):
    meal: Literal["lunch", "dinner"]


class RestaurantRequest(Preferences, Location):
    pass


class HomeRequest(Preferences):
    ingredients: list[str] = Field(min_length=3, max_length=5)


class MoodRequest(Profile):
    mood: Mood | None = None  # None이면 취향 기록만으로 고른다
    ceiling: int = Field(5, ge=1, le=8)  # 가격표 단계. 8은 "가장 비싼 것으로도 모자람"


class MoodPlacesRequest(Profile, Location):
    dish: DishId


class GeocodeRequest(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    lang: Lang = "ko"


class PartnerIn(BaseModel):
    kind: Literal["certified", "ad"]
    name: str = Field(min_length=1, max_length=80)
    cuisine: Cuisine
    dish: DishId | Literal[""] = ""
    address: str = Field(min_length=2, max_length=200)
    url: HttpUrl | Literal[""] = ""
    note: str = Field("", max_length=140)
    ends_on: str = Field("", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
