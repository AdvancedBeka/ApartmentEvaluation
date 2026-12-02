"""Правило многофакторной оценки из НИРМ 03.

Индекс и пороги считаются здесь, а не в языковой модели.
Q = 0,20·T + 0,15·K + 0,35·S + 0,15·A + 0,15·G
Q ≥ 4,00 — допустить; 3,20 ≤ Q < 4,00 — доработать; Q < 3,20 — переснять.
"""

from decimal import Decimal, ROUND_HALF_UP

FACTORS = ("T", "K", "S", "A", "G")
WEIGHTS = {
    "T": Decimal("0.20"),
    "K": Decimal("0.15"),
    "S": Decimal("0.35"),
    "A": Decimal("0.15"),
    "G": Decimal("0.15"),
}
FACTOR_TITLES = {
    "T": "Техническое качество",
    "K": "Композиция",
    "S": "Семантическая информативность",
    "A": "Эстетика",
    "G": "Готовность к публикации",
}
PUBLISH = Decimal("4.00")
REVISE = Decimal("3.20")

RECOMMENDATIONS = {
    "T": "Увеличить освещённость, исключить смаз и при пересвете окна изменить экспозицию или время съёмки.",
    "K": "Выровнять вертикали, отойти так, чтобы помещение читалось целиком, и уменьшить широкоугольную дисторсию.",
    "S": "Показать функциональные зоны комнаты целиком, а не отдельный фрагмент или заставленный передний план.",
    "A": "Убрать визуальный беспорядок и лишние предметы переднего плана.",
    "G": "Кадр ещё не собран как карточка объявления: частные признаки не складываются в цельное представление объекта.",
}

REQUIRED_ROOMS = ("гостиная", "кухня", "санузел")
ROOM_ALIASES = {
    "ванная": "санузел",
    "ванная комната": "санузел",
    "санузел": "санузел",
    "туалет": "санузел",
    "душ": "санузел",
    "гостиная": "гостиная",
    "зал": "гостиная",
    "гостинная": "гостиная",
    "жилая комната": "гостиная",
    "комната": "гостиная",
    "кухня": "кухня",
    "кухня-гостиная": "кухня",
    "спальня": "спальня",
    "коридор": "коридор",
    "прихожая": "коридор",
    "фасад": "фасад",
    "другое": "другое",
    "living room": "гостиная",
    "kitchen": "кухня",
    "bathroom": "санузел",
    "bedroom": "спальня",
    "hallway": "коридор",
    "corridor": "коридор",
}

# Профили из контрольного эксперимента НИРМ 03. Решение считается тем же правилом.
CONTROL_SCENARIOS = (
    {
        "name": "Тёмная ванная со смазом",
        "room_type": "санузел",
        "scores": {"T": "2.0", "K": "3.0", "S": "3.5", "A": "2.0", "G": "2.0"},
    },
    {
        "name": "Светлая гостиная, полный обзор",
        "room_type": "гостиная",
        "scores": {"T": "4.6", "K": "4.4", "S": "4.7", "A": "4.5", "G": "4.6"},
    },
    {
        "name": "Кухня с пересветом окна",
        "room_type": "кухня",
        "scores": {"T": "2.4", "K": "3.6", "S": "4.2", "A": "2.8", "G": "2.7"},
    },
    {
        "name": "Спальня с визуальным беспорядком",
        "room_type": "спальня",
        "scores": {"T": "4.2", "K": "3.2", "S": "2.2", "A": "2.5", "G": "2.4"},
    },
    {
        "name": "Коридор с завалом вертикалей",
        "room_type": "коридор",
        "scores": {"T": "3.6", "K": "2.0", "S": "3.5", "A": "2.4", "G": "2.5"},
    },
    {
        "name": "Эстетичный, но пустой фрагмент",
        "room_type": "гостиная",
        "scores": {"T": "4.8", "K": "4.4", "S": "2.0", "A": "4.7", "G": "3.8"},
    },
)


def as_decimal(value) -> Decimal:
    return Decimal(str(value))


def clamp_score(value) -> Decimal:
    score = as_decimal(value)
    if score < Decimal("1"):
        return Decimal("1.0")
    if score > Decimal("5"):
        return Decimal("5.0")
    return score


def normalize_scores(raw: dict) -> dict:
    missing = [name for name in FACTORS if name not in raw]
    if missing:
        raise ValueError("В профиле нет оценок: " + ", ".join(missing))
    return {name: clamp_score(raw[name]) for name in FACTORS}


def quality_index(scores: dict) -> Decimal:
    profile = normalize_scores(scores)
    return sum(WEIGHTS[name] * profile[name] for name in FACTORS)


def format_score(value, places="0.01") -> str:
    rounded = as_decimal(value).quantize(Decimal(places), rounding=ROUND_HALF_UP)
    return f"{rounded}".replace(".", ",")


def decide(index: Decimal) -> str:
    if index >= PUBLISH:
        return "Допустить"
    if index >= REVISE:
        return "Доработать"
    return "Переснять"


def weakest_factor(scores: dict) -> str:
    profile = normalize_scores(scores)
    return min(FACTORS, key=lambda name: (profile[name], FACTORS.index(name)))


def recommendation_for(scores: dict) -> str:
    profile = normalize_scores(scores)
    if all(profile[name] >= Decimal("4") for name in FACTORS):
        return "Существенная правка не требуется. Кадр можно публиковать."
    return RECOMMENDATIONS[weakest_factor(profile)]


def normalize_room(name: str) -> str:
    key = " ".join(str(name).strip().lower().split())
    return ROOM_ALIASES.get(key, key or "другое")


def missing_rooms(room_types) -> list:
    present = {normalize_room(room) for room in room_types}
    return [room for room in REQUIRED_ROOMS if room not in present]


def evaluate_profile(scores: dict, room_type: str = "другое", name: str = "") -> dict:
    profile = normalize_scores(scores)
    index = quality_index(profile)
    factor = weakest_factor(profile)
    return {
        "name": name,
        "room_type": normalize_room(room_type),
        "scores": {key: format_score(profile[key], "0.1") for key in FACTORS},
        "scores_raw": {key: float(profile[key]) for key in FACTORS},
        "weakest": factor,
        "weakest_title": FACTOR_TITLES[factor],
        "q": format_score(index),
        "q_raw": float(index),
        "decision": decide(index),
        "recommendation": recommendation_for(profile),
    }


def evaluate_control_set() -> list:
    return [
        evaluate_profile(item["scores"], item["room_type"], item["name"])
        for item in CONTROL_SCENARIOS
    ]
