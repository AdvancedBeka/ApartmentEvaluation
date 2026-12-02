"""Сервис оценки фотографий жилья: балл по кадрам и описание квартиры."""

import asyncio
import sys
from decimal import Decimal
from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scoring import decide, evaluate_profile, format_score, missing_rooms, normalize_room
from technical import enhance_photo
from vision import VisionError, assess_image, describe_home, load_api_key, load_model

app = FastAPI(title="Баспана")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_FILES = 12


def client_error(error: Exception) -> str:
    text = str(error).lower()
    if "ключ" in text:
        return "Оценка временно недоступна. Ключ сервиса не задан в файле .env."
    if "не удалось открыть" in text or "прочитать файл" in text:
        return "Не удалось открыть файл. Нужен JPG или PNG."
    return "Не удалось оценить фотографию. Попробуйте ещё раз."


def album_verdict(results: list[dict]) -> dict:
    indexes = [Decimal(str(item["q_raw"])) for item in results]
    mean = sum(indexes, Decimal("0")) / Decimal(len(indexes))
    decision = decide(mean)
    worst = min(results, key=lambda item: Decimal(str(item["q_raw"])))
    if decision == "Допустить":
        advice = "Фотографии можно ставить в объявление."
    else:
        advice = worst["recommendation"]
    return {"score": format_score(mean), "decision": decision, "advice": advice}


def public_photo(result: dict, vision: dict) -> dict:
    return {
        "name": result["name"],
        "room_type": result["room_type"],
        "scores": result["scores"],
        "scores_raw": result["scores_raw"],
        "q": result["q"],
        "decision": result["decision"],
        "recommendation": result["recommendation"],
        "caption": vision.get("seen", ""),
        "note": vision.get("defect", ""),
    }


async def assess_upload(upload: UploadFile, key: str, model: str) -> dict:
    name = upload.filename or "фото"
    raw = await upload.read()
    try:
        vision = await asyncio.to_thread(assess_image, raw, key, model)
        result = evaluate_profile(vision["scores"], vision["room_type"], name)
        return {"ok": True, "raw": raw, "result": result, "vision": vision}
    except VisionError as error:
        return {"ok": False, "name": name, "error": client_error(error)}
    except Exception:
        return {"ok": False, "name": name, "error": "Не удалось открыть файл. Нужен JPG или PNG."}


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/enhance")
async def enhance(file: UploadFile = File(...)):
    raw = await file.read()
    if not raw:
        return JSONResponse({"ok": False, "error": "Файл пустой."}, status_code=400)
    try:
        enhanced = await asyncio.to_thread(enhance_photo, raw)
    except Exception:
        return JSONResponse(
            {"ok": False, "error": "Не удалось обработать фотографию. Нужен JPG или PNG."},
            status_code=400,
        )
    return Response(content=enhanced, media_type="image/jpeg")


@app.post("/api/analyze")
async def analyze(files: list[UploadFile] = File(...)):
    if not files:
        return JSONResponse({"ok": False, "error": "Добавьте хотя бы одну фотографию."}, status_code=400)
    if len(files) > MAX_FILES:
        return JSONResponse(
            {"ok": False, "error": f"Можно загрузить не больше {MAX_FILES} фотографий."},
            status_code=400,
        )

    key = load_api_key()
    model = load_model()
    if not key:
        return JSONResponse(
            {"ok": False, "error": "Оценка временно недоступна. Ключ сервиса не задан в файле .env."},
            status_code=503,
        )

    assessed = await asyncio.gather(*(assess_upload(upload, key, model) for upload in files))
    ready = [item for item in assessed if item["ok"]]
    failed = [item for item in assessed if not item["ok"]]
    if not ready:
        message = failed[0]["error"] if failed else "Не удалось оценить фотографии."
        return JSONResponse({"ok": False, "error": message}, status_code=502)

    photos = []
    for index, item in enumerate(assessed):
        if item["ok"]:
            photos.append({"ok": True, "index": index, **public_photo(item["result"], item["vision"])})
        else:
            photos.append({"ok": False, "index": index, "name": item["name"], "error": item["error"]})
    ready_photos = [photo for photo in photos if photo["ok"]]
    verdict = album_verdict([item["result"] for item in ready])
    notes = "\n".join(
        f"- {photo['room_type']}: {photo['caption']}"
        + (f" Замечание: {photo['note']}" if photo["note"] else "")
        for photo in ready_photos
    )
    try:
        listing = await asyncio.to_thread(
            describe_home,
            [item["raw"] for item in ready],
            notes,
            key,
            model,
        )
    except Exception:
        listing = {
            "title": "Квартира по загруженным фотографиям",
            "description": " ".join(
                f"{photo['room_type'].capitalize()}: {photo['caption']}".strip()
                for photo in ready_photos
                if photo["caption"]
            )
            or "По этим снимкам видно жилое помещение. Добавьте фото комнат, чтобы описание стало точнее.",
        }

    gaps = missing_rooms(normalize_room(photo["room_type"]) for photo in ready_photos)
    warning = ""
    if failed:
        warning = "Не все файлы удалось разобрать: " + "; ".join(
            f"{item['name']}: {item['error']}" for item in failed
        )
    return {
        "ok": True,
        "title": listing["title"],
        "description": listing["description"],
        "score": verdict["score"],
        "decision": verdict["decision"],
        "advice": verdict["advice"],
        "missing_rooms": gaps,
        "warning": warning,
        "photos": photos,
    }
