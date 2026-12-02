"""Визуальная оценка и описание квартиры.

Ключ и имя модели читаются из окружения или из файла .env рядом с этим модулем.
Итоговый балл по факторам считает scoring, текст объявления пишет модель.
"""

import base64
import json
import os
import re
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image

API_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "qwen/qwen3-vl-30b-a3b-instruct"
MODELS = (
    "qwen/qwen3-vl-30b-a3b-instruct",
    "qwen/qwen3-vl-235b-a22b-instruct",
    "qwen/qwen3-vl-8b-instruct",
)


def _env_file() -> dict:
    path = Path(__file__).resolve().parent / ".env"
    if not path.exists():
        return {}
    values = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key:
            values[key] = value.strip().strip('"').strip("'")
    return values

SYSTEM_PROMPT = (
    "Ты модуль визуальной оценки фотографии недвижимости. "
    "Отвечай только одним JSON-объектом, без markdown и без пояснений вокруг."
)

USER_PROMPT = """
Оцени фотографию для карточки объявления о продаже или аренде жилья.
Верни JSON такой формы:
{
  "room_type": "гостиная | кухня | санузел | спальня | коридор | фасад | другое",
  "scores": {"T": 0, "K": 0, "S": 0, "A": 0, "G": 0},
  "seen": "что именно видно на кадре, одно предложение",
  "defect": "главный недостаток кадра или пустая строка, если его нет"
}
Шкала каждой оценки от 1 до 5, шаг 0.1.
T — техническое качество: резкость, экспозиция, шум, цветовой баланс.
K — композиция: ракурс, вертикали, кадрирование, читается ли помещение.
S — семантическая информативность: понятен ли тип комнаты и показана ли она достаточно полно. Красивый, но пустой фрагмент получает низкую S.
A — эстетика: порядок, свет как впечатление, визуальный шум.
G — готовность этого кадра к публикации в объявлении.
Не оценивай цену, район и юридическую чистоту объекта. Не вычисляй общий балл.
""".strip()


class VisionError(RuntimeError):
    pass


def load_api_key() -> str:
    return _env_file().get("OPENROUTER_API_KEY") or os.environ.get("OPENROUTER_API_KEY", "").strip()


def load_model() -> str:
    return (
        _env_file().get("OPENROUTER_MODEL")
        or os.environ.get("OPENROUTER_MODEL", "").strip()
        or DEFAULT_MODEL
    )


def prepare_jpeg(image_bytes: bytes, max_side: int = 1280) -> bytes:
    image = Image.open(BytesIO(image_bytes)).convert("RGB")
    image.thumbnail((max_side, max_side))
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            cleaned = cleaned[start : end + 1]
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise VisionError("Модель вернула не объект JSON.")
    return data


def _complete(api_key: str, model: str, messages: list, temperature: float, timeout: int) -> dict:
    if not api_key:
        raise VisionError("Ключ сервиса не задан.")
    response = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": temperature,
            "messages": messages,
        },
        timeout=timeout,
    )
    if response.status_code != 200:
        raise VisionError(f"Сервис анализа ответил {response.status_code}.")
    payload = response.json()
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise VisionError("Сервис анализа вернул пустой ответ.") from error
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    try:
        return _extract_json(str(content))
    except json.JSONDecodeError as error:
        raise VisionError("Не удалось прочитать ответ сервиса.") from error


def _image_part(image_bytes: bytes) -> dict:
    encoded = base64.b64encode(prepare_jpeg(image_bytes)).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}}


def assess_image(image_bytes: bytes, api_key: str, model: str = DEFAULT_MODEL, timeout: int = 90) -> dict:
    parsed = _complete(
        api_key,
        model,
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": USER_PROMPT},
                    _image_part(image_bytes),
                ],
            },
        ],
        temperature=0.1,
        timeout=timeout,
    )
    scores = parsed.get("scores") or {}
    missing = [name for name in ("T", "K", "S", "A", "G") if name not in scores]
    if missing:
        raise VisionError("В ответе нет оценок: " + ", ".join(missing))
    return {
        "room_type": str(parsed.get("room_type") or "другое"),
        "scores": scores,
        "seen": str(parsed.get("seen") or "").strip(),
        "defect": str(parsed.get("defect") or "").strip(),
        "model": model,
    }


DESCRIBE_SYSTEM = (
    "Ты редактор объявлений о жилье. Пишешь по-русски, спокойно и конкретно, "
    "как в карточке на сайте недвижимости. Отвечай только одним JSON-объектом."
)

DESCRIBE_PROMPT = """
Посмотри фотографии одной квартиры и напиши описание для объявления.
Не выдумывай адрес, город, площадь, этаж, цену, год дома и то, чего не видно на снимках.
Не пиши баллы и не объясняй, как считалась оценка.
Верни JSON:
{
  "title": "короткий заголовок до 90 знаков",
  "description": "5–7 предложений: какие помещения видны, свет, порядок, состояние отделки и что важно человеку, который выбирает жильё"
}
Кратко по кадрам:
{notes}
""".strip()


def describe_home(images: list, notes: str, api_key: str, model: str = DEFAULT_MODEL, timeout: int = 120) -> dict:
    prompt = DESCRIBE_PROMPT.replace("{notes}", notes or "комментариев нет")
    content = [{"type": "text", "text": prompt}]
    content.extend(_image_part(image) for image in images[:8])
    parsed = _complete(
        api_key,
        model,
        [
            {"role": "system", "content": DESCRIBE_SYSTEM},
            {"role": "user", "content": content},
        ],
        temperature=0.4,
        timeout=timeout,
    )
    title = str(parsed.get("title") or "").strip()
    description = str(parsed.get("description") or "").strip()
    if not description:
        raise VisionError("В ответе нет описания квартиры.")
    return {"title": title[:120], "description": description[:1800]}
