"""기분 추천용 메뉴와 기분별 맛 가중치.

맛 태그: sweet 단맛, rich 기름지고 든든함, spicy 매운맛, comfort 따뜻하고 익숙함, exciting 자극적이고 색다름,
soup 뜨끈한 국물, easy 한 그릇으로 끝나고 배달·포장이 쉬움, date 같이 나눠 먹거나 분위기 내기 좋음,
smelly 마늘·연기·향이 강하게 남음(설렘에서는 감점).
가격대는 0~7 단계이고 통화마다 실제 금액표(PRICE_LADDERS)가 따로 있다. 환율 계산이 아니라 그 나라 물가 감각.
"""
from .recipes import INGREDIENTS

PRICE_LADDERS = {
    "KRW": [5000, 8000, 10000, 12000, 15000, 20000, 30000, 50000],
    "USD": [6, 10, 13, 16, 20, 28, 40, 60],
    "JPY": [500, 800, 1000, 1200, 1500, 2000, 3000, 5000],
    "CNY": [15, 25, 35, 45, 60, 90, 150, 250],
}

# evidence: research 연구 결과 / weak 근거 약함 / folk 연구로 확인 안 된 속설
MOODS = {
    "angry": ({"spicy": 1.0, "exciting": 0.4}, "folk"),
    "stressed": ({"sweet": 0.8, "rich": 1.0}, "research"),
    "tired": ({"rich": 1.0, "comfort": 0.3}, "research"),
    "sad": ({"comfort": 0.8, "sweet": 0.6}, "weak"),
    "lonely": ({"comfort": 1.0}, "research"),
    "bored": ({"exciting": 1.0, "spicy": 0.3}, "research"),
    "proud": ({"rich": 0.8, "sweet": 0.4, "exciting": 0.4}, "folk"),  # 수고했다. 예전 '기쁨'을 대체
    "hangover": ({"soup": 1.0, "spicy": 0.4}, "folk"),
    "lazy": ({"easy": 1.0, "comfort": 0.3}, "folk"),
    "excited": ({"date": 1.0, "exciting": 0.3, "smelly": -0.8}, "folk"),  # 설렘(데이트)
}

# id | 한국어 | English | 日本語 | 中文 | 종류 | 가격대 | 맛 | 재료 종류 | 알레르겐 | 상호 검색어
_RAW = """
kongnamul|콩나물국밥|Bean sprout rice soup|コンナムルクッパ|豆芽汤饭|korean|0|soup,comfort,soup,easy|fish,egg|soy,egg,fish|콩나물국밥,콩나물
convenience|편의점 도시락|Convenience store lunch box|コンビニ弁当|便利店便当|korean|0|comfort,easy|meat,egg|egg,soy,wheat,milk|편의점,GS25,CU,コンビニ
gimbap|김밥|Gimbap|キンパ|韩式紫菜包饭|korean|0|comfort,easy|meat,egg,fish|egg,soy,wheat,sesame,fish|gimbap,김밥,キンパ
tteokbokki|떡볶이|Tteokbokki|トッポッキ|辣炒年糕|korean|0|spicy,sweet,easy|fish|wheat,soy,fish|tteokbokki,떡볶이,분식
sweet_potato|군고구마|Roasted sweet potato|焼き芋|烤红薯|other|0|sweet,comfort|plant||sweet potato,고구마,焼き芋
egg_toast|길거리 토스트|Korean egg toast|韓国屋台風トースト|韩式街头吐司|burger|0|sweet,rich,easy|egg,dairy|egg,wheat,milk|toast,토스트
jajangmyeon|짜장면|Jajangmyeon|ジャージャー麺|韩式炸酱面|chinese|1|sweet,rich,comfort,easy|pork|wheat,soy|jajang,짜장,반점,중화
udon|우동|Udon|うどん|乌冬面|japanese|1|comfort,soup,easy|fish|wheat,soy,fish|udon,우동,うどん
burger|햄버거|Burger|ハンバーガー|汉堡|burger|1|rich,easy|meat|wheat,milk,egg,sesame,soy|burger,버거,バーガー
tacos|타코|Tacos|タコス|塔可|mexican|1|spicy,exciting,date|meat|wheat|taco,타코,タコス
haejangguk|해장국|Haejangguk (hangover soup)|ヘジャングク(酔い覚ましスープ)|韩式解酒汤|korean|1|spicy,comfort,soup,smelly|meat|soy|해장국,해장
gukbap|국밥|Gukbap (rice soup)|クッパ|韩式汤饭|korean|1|comfort,soup,easy,smelly|pork|soy|gukbap,국밥
juk|전복죽|Abalone rice porridge|アワビ粥|鲍鱼粥|korean|2|comfort,easy|shellfish|shellfish,sesame,soy|전복죽,죽,粥
kimchi_stew|김치찌개|Kimchi stew|キムチチゲ|泡菜汤|korean|2|spicy,comfort,soup,smelly|pork,shellfish|soy,fish,shellfish|kimchi,김치찌개,찌개
sundubu|순두부찌개|Soft tofu stew|スンドゥブチゲ|嫩豆腐汤|korean|2|spicy,comfort,soup|shellfish,egg|soy,egg,shellfish|tofu,순두부,スンドゥブ
bibimbap|비빔밥|Bibimbap|ビビンバ|石锅拌饭|korean|2|comfort,easy|meat,egg|egg,soy,wheat,sesame|bibimbap,비빔밥,ビビンバ
jjamppong|짬뽕|Jjamppong (spicy seafood noodles)|韓国風ちゃんぽん|韩式海鲜辣汤面|chinese|2|spicy,exciting,soup|shellfish,pork|wheat,shellfish,soy|jjamppong,짬뽕,반점
ramen|라멘|Ramen|ラーメン|日式拉面|japanese|2|rich,comfort,soup|pork|wheat,soy,egg,sesame|ramen,라멘,ラーメン
falafel|팔라펠 랩|Falafel wrap|ファラフェルラップ|法拉费卷|mediterranean|2|exciting|plant|wheat,sesame|falafel,팔라펠
pho|쌀국수|Pho|フォー|越南河粉|southeast_asian|2|comfort,soup|meat,fish|fish|pho,쌀국수,フォー
tonkatsu|돈가스|Tonkatsu|とんかつ|日式炸猪排|japanese|3|rich|pork|wheat,egg,soy,milk|katsu,돈가스,돈까스,とんかつ
jeyuk|제육덮밥|Spicy pork rice bowl|豚肉のピリ辛丼|韩式辣炒猪肉饭|korean|3|spicy,rich,easy|pork|soy,wheat,sesame|제육,기사식당
pad_thai|팟타이|Pad thai|パッタイ|泰式炒河粉|southeast_asian|3|sweet,exciting,date|shellfish,egg|peanut,shellfish,fish,egg,soy|thai,팟타이,タイ
veg_curry|채소 커리|Vegetable curry|野菜カレー|蔬菜咖喱|indian|3|comfort,spicy|plant||curry,커리,카레,カレー
salad_bowl|샐러드 볼|Salad bowl|サラダボウル|沙拉碗|salad|3|exciting|plant|treenut,sesame|salad,샐러드,サラダ
pancakes|팬케이크 브런치|Pancake brunch|パンケーキ|松饼早午餐|western|3|sweet,date|egg,dairy|wheat,egg,milk|pancake,brunch,팬케이크,브런치
malatang|마라탕|Malatang|麻辣湯|麻辣烫|chinese|4|spicy,exciting,soup,smelly|meat|soy,wheat,sesame,peanut|마라탕,마라,mala,麻辣
guobaorou|꿔바로우|Sweet and sour pork (guo bao rou)|鍋包肉|锅包肉|chinese|4|sweet,rich,date|pork|wheat,soy|꿔바로우,양꼬치,반점
pasta|파스타|Pasta|パスタ|意大利面|italian|4|comfort,rich,date|dairy|wheat,milk,egg|pasta,파스타,パスタ,trattoria
burrito_bowl|부리토 볼|Burrito bowl|ブリトーボウル|墨西哥卷饼碗|mexican|4|exciting,easy|meat|milk|burrito,부리토,ブリトー
salmon_bowl|연어덮밥|Salmon rice bowl|サーモン丼|三文鱼盖饭|japanese|4|exciting,easy,date|fish|fish,soy|salmon,연어,サーモン
jjimdak|찜닭|Jjimdak (soy-braised chicken)|チムタク|安东炖鸡|korean|4|sweet,comfort,rich,date|meat|soy,wheat|jjimdak,찜닭
fried_chicken|치킨|Korean fried chicken|韓国風フライドチキン|韩式炸鸡|chicken|5|rich,exciting,easy,date|meat|wheat,soy,egg,milk|chicken,치킨,チキン
pizza|피자|Pizza|ピザ|披萨|pizza|5|rich,easy,date|dairy|wheat,milk|pizza,피자,ピザ
samgyeopsal|삼겹살|Grilled pork belly|サムギョプサル|韩式烤五花肉|korean|5|rich,exciting,smelly|pork|soy,sesame|samgyeopsal,삼겹살,고기
dakgalbi|닭갈비|Dakgalbi|タッカルビ|春川铁板鸡|korean|5|spicy,sweet,smelly|meat|soy,wheat|dakgalbi,닭갈비,タッカルビ
kebab_plate|케밥 플레이트|Kebab plate|ケバブプレート|烤肉拼盘|mediterranean|5|rich,date|meat|wheat,milk,sesame|kebab,케밥,ケバブ
sushi|초밥 세트|Sushi set|寿司セット|寿司拼盘|japanese|6|exciting,date|fish,shellfish|fish,shellfish,soy,egg|sushi,초밥,스시,寿司
jokbal|족발|Jokbal (braised pork trotters)|チョッパル|韩式酱猪蹄|korean|6|rich,comfort,smelly|pork|soy,wheat|jokbal,족발
hotpot|훠궈|Hot pot|火鍋|火锅|chinese|6|spicy,exciting,comfort,soup,smelly|meat|soy,sesame,wheat,peanut|hot pot,훠궈,火鍋,火锅
shabu|샤브샤브|Shabu-shabu|しゃぶしゃぶ|日式涮涮锅|japanese|6|comfort,soup,date|meat|soy,sesame,wheat|shabu,샤브,しゃぶ
veg_set|채식 한상|Korean vegetarian set meal|韓国の精進定食|韩式素食套餐|salad|6|comfort|plant|soy,sesame,wheat|vegetarian,vegan,채식,비건
hanwoo|한우 구이|Korean beef barbecue|韓牛焼肉|韩牛烤肉|korean|7|rich,exciting,date|meat|soy,sesame|bbq,한우,焼肉
steak|스테이크|Steak|ステーキ|牛排|western|7|rich,date|meat|milk|steak,스테이크,ステーキ
sashimi|모둠회|Sashimi platter|刺身盛り合わせ|生鱼片拼盘|seafood|7|exciting,date|fish,shellfish|fish,shellfish,soy|sashimi,횟집,刺身
"""


def _parse(line: str) -> dict:
    cells = line.split("|")
    id_, ko, en, ja, zh, cuisine, level, tags, kinds, allergens, words = cells
    return {"id": id_, "names": {"ko": ko, "en": en, "ja": ja, "zh": zh}, "cuisine": cuisine,
            "level": int(level), "tags": set(tags.split(",")), "kinds": set(kinds.split(",")),
            "allergens": set(filter(None, allergens.split(","))), "words": words.split(",")}


DISHES = {d["id"]: d for d in map(_parse, _RAW.strip().splitlines())}
assert all(k in {"plant", *(v[0] for v in INGREDIENTS.values())} for d in DISHES.values() for k in d["kinds"])
