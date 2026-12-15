"""식당 데이터 출처. 새 출처는 search(lat, lng, radius_m, excluded) -> list[Place] 만 맞추면 된다."""
import math


class ProviderError(Exception):
    """사용자에게 그대로 보여줄 수 있는 메시지를 담는다."""


def distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    a1, a2 = math.radians(lat1), math.radians(lat2)
    h = (math.sin((a2 - a1) / 2) ** 2
         + math.cos(a1) * math.cos(a2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2)
    return round(12742000 * math.asin(math.sqrt(h)))
