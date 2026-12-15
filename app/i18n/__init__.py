"""번역 데이터. 화면 문구는 web/locales, 음식 데이터 번역은 여기."""
from pathlib import Path

LANGS = ("ko", "en", "ja", "zh")
HERE = Path(__file__).parent

LABELS = {
    "cuisines": {
        "korean": ("한식", "Korean", "韓国料理", "韩餐"),
        "japanese": ("일식", "Japanese", "和食", "日料"),
        "chinese": ("중식", "Chinese", "中華", "中餐"),
        "southeast_asian": ("동남아", "Southeast Asian", "東南アジア", "东南亚菜"),
        "indian": ("인도", "Indian", "インド料理", "印度菜"),
        "italian": ("이탈리안", "Italian", "イタリアン", "意大利菜"),
        "pizza": ("피자", "Pizza", "ピザ", "披萨"),
        "chicken": ("치킨", "Fried chicken", "フライドチキン", "炸鸡"),
        "burger": ("버거·샌드위치", "Burgers & sandwiches", "バーガー・サンド", "汉堡三明治"),
        "mexican": ("멕시칸", "Mexican", "メキシカン", "墨西哥菜"),
        "western": ("양식·스테이크", "Steak & Western", "洋食・ステーキ", "西餐牛排"),
        "seafood": ("해산물", "Seafood", "シーフード", "海鲜"),
        "mediterranean": ("지중해·중동", "Mediterranean", "地中海・中東", "地中海中东菜"),
        "salad": ("샐러드·채식", "Salad & vegetarian", "サラダ・菜食", "沙拉素食"),
        "other": ("기타", "Other", "その他", "其他"),
    },
    "diets": {
        "none": ("제한 없음", "No restrictions", "制限なし", "无限制"),
        "vegetarian": ("베지테리언", "Vegetarian", "ベジタリアン", "蛋奶素"),
        "vegan": ("비건", "Vegan", "ヴィーガン", "纯素"),
        "pescatarian": ("페스코", "Pescatarian", "ペスカタリアン", "鱼素"),
        "halal": ("할랄", "Halal", "ハラール", "清真"),
    },
    "allergens": {
        "egg": ("달걀", "Egg", "卵", "鸡蛋"), "milk": ("우유", "Milk", "乳", "牛奶"),
        "wheat": ("밀", "Wheat", "小麦", "小麦"), "soy": ("대두", "Soy", "大豆", "大豆"),
        "peanut": ("땅콩", "Peanut", "落花生", "花生"), "treenut": ("견과류", "Tree nuts", "ナッツ類", "坚果"),
        "fish": ("생선", "Fish", "魚", "鱼"), "shellfish": ("갑각류·조개", "Shellfish", "甲殻類・貝", "甲壳类贝类"),
        "sesame": ("참깨", "Sesame", "ごま", "芝麻"),
    },
}


def labels(kind: str, lang: str) -> dict[str, str]:
    i = LANGS.index(lang)
    return {k: v[i] for k, v in LABELS[kind].items()}


def _ingredients() -> dict[str, dict[str, str]]:
    table = {lang: {} for lang in LANGS}
    for line in (HERE / "ingredients.tsv").read_text().strip().splitlines():
        cells = line.split("\t")
        for lang, text in zip(LANGS, cells):
            table[lang][cells[0]] = text
    return table


def _recipes() -> dict[str, dict[str, dict]]:
    table = {}
    for lang in LANGS[1:]:
        table[lang] = {}
        for line in (HERE / f"recipes.{lang}.txt").read_text().strip().splitlines():
            key, name, steps = line.split("|")
            table[lang][key] = {"name": name, "steps": steps.split("/")}
    return table


INGREDIENT_NAMES = _ingredients()
RECIPE_TEXT = _recipes()
