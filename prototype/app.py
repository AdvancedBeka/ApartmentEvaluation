"""Прототип для показа научному руководителю.

Фотография проходит технический модуль (OpenCV) и визуальную модель Qwen.
Индекс Q, решение и текст рекомендации считаются локальным правилом НИРМ 03.
"""

import os
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image

from scoring import (
    FACTOR_TITLES,
    FACTORS,
    evaluate_control_set,
    evaluate_profile,
    missing_rooms,
    normalize_room,
)
from technical import analyze_technical
from vision import DEFAULT_MODEL, MODELS, VisionError, assess_image, load_api_key

ROOT = Path(__file__).resolve().parent


def load_env_file():
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file()

st.set_page_config(
    page_title="Оценка фотографий недвижимости",
    page_icon="🏠",
    layout="wide",
)

DECISION_COLOR = {
    "Допустить": "#1b7f4e",
    "Доработать": "#b86e00",
    "Переснять": "#a12622",
}


def badge(decision: str) -> str:
    color = DECISION_COLOR.get(decision, "#333333")
    return (
        f"<span style='background:{color};color:white;padding:4px 10px;"
        f"border-radius:6px;font-weight:600'>{decision}</span>"
    )


def choose_scores(model_scores: dict, technical_t: float, source: str) -> dict:
    scores = {name: model_scores[name] for name in FACTORS}
    if source == "Только OpenCV":
        scores["T"] = technical_t
    elif source == "Среднее OpenCV и Qwen":
        scores["T"] = round((float(model_scores["T"]) + technical_t) / 2, 2)
    return scores


def render_result(result: dict, image=None, technical=None, note=None):
    left, right = st.columns([1, 1.3])
    with left:
        if image is not None:
            st.image(image, use_container_width=True)
        st.markdown(f"**{result['name'] or 'Кадр'}**")
        st.markdown(badge(result["decision"]), unsafe_allow_html=True)
        st.markdown(f"Индекс **Q = {result['q']}**")
        st.caption(f"Тип помещения: {result['room_type']}")
    with right:
        table = pd.DataFrame(
            [
                {
                    "Фактор": f"{name} · {FACTOR_TITLES[name]}",
                    "Оценка": result["scores"][name],
                }
                for name in FACTORS
            ]
        )
        st.dataframe(table, hide_index=True, use_container_width=True)
        st.markdown(f"**Слабый фактор:** {result['weakest_title']}")
        st.write(result["recommendation"])
        if note:
            st.caption(note)
        if technical:
            st.caption(
                "OpenCV: "
                f"T = {technical['T']}, резкость {technical['sharpness_var']}, "
                f"доля теней {technical['dark_share']}, доля пересвета {technical['bright_share']}, "
                f"шум {technical['noise']}"
            )


def render_album(rooms):
    gaps = missing_rooms(rooms)
    if not rooms:
        return
    if gaps:
        st.warning(
            "Альбом объекта неполный. Нет кадров: " + ", ".join(gaps) + ". "
            "Для жилой квартиры правило НИРМ 03 ждёт общий вид гостиной, кухню и санузел. "
            "Предупреждение не отменяет оценку отдельного кадра."
        )
    else:
        st.success("Обязательный комплект есть: гостиная, кухня и санузел.")


st.title("Многофакторная оценка изображений недвижимости")
st.caption(
    "Прототип магистерского исследования. "
    "Тұрсын Бекмырза, ОП 7М06136 «Информационные системы». "
    "Q = 0,20·T + 0,15·K + 0,35·S + 0,15·A + 0,15·G."
)

if "api_key" not in st.session_state:
    st.session_state.api_key = load_api_key()

with st.sidebar:
    st.header("Модель")
    st.text_input(
        "Ключ OpenRouter",
        type="password",
        key="api_key",
        help="Ключ создаётся на openrouter.ai. В отчёт и в репозиторий он не записывается.",
    )
    st.selectbox("Визуальная модель Qwen", MODELS, index=0, key="model")
    st.radio(
        "Откуда брать техническую оценку T",
        ("Оценка Qwen", "Только OpenCV", "Среднее OpenCV и Qwen"),
        key="t_source",
    )
    st.markdown(
        "K, S, A и G всегда берёт Qwen: это содержательная оценка кадра. "
        "Q, пороги и текст рекомендации считает локальное правило, а не модель."
    )

tab_live, tab_control = st.tabs(["Проверка своих фотографий", "Контрольные сценарии НИРМ 03"])

with tab_control:
    st.markdown(
        "Эти шесть профилей взяты из отчёта НИРМ 03. "
        "Модель здесь не вызывается: на экране видно, что правило само отличает "
        "резкий, но бессодержательный кадр от кадра, который можно публиковать."
    )
    rows = evaluate_control_set()
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Сценарий": row["name"],
                    "T": row["scores"]["T"],
                    "K": row["scores"]["K"],
                    "S": row["scores"]["S"],
                    "A": row["scores"]["A"],
                    "G": row["scores"]["G"],
                    "Q": row["q"],
                    "Решение": row["decision"],
                    "Слабый фактор": row["weakest"],
                }
                for row in rows
            ]
        ),
        hide_index=True,
        use_container_width=True,
    )
    chosen = st.selectbox("Разбор сценария", [row["name"] for row in rows])
    selected = next(row for row in rows if row["name"] == chosen)
    render_result(selected)
    render_album([row["room_type"] for row in rows])

with tab_live:
    uploads = st.file_uploader(
        "Фотографии одного объекта",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=True,
    )
    run = st.button("Оценить", type="primary", disabled=not uploads)
    if run:
        results = []
        progress = st.progress(0)
        for index, upload in enumerate(uploads, start=1):
            raw = upload.getvalue()
            image = Image.open(BytesIO(raw)).convert("RGB")
            technical = analyze_technical(np.array(image))
            try:
                vision = assess_image(raw, st.session_state.api_key.strip(), st.session_state.model)
            except VisionError as error:
                st.error(f"{upload.name}: {error}")
                progress.progress(index / len(uploads))
                continue
            scores = choose_scores(vision["scores"], technical["T"], st.session_state.t_source)
            result = evaluate_profile(scores, vision["room_type"], upload.name)
            result["seen"] = vision["seen"]
            result["defect"] = vision["defect"]
            result["model"] = vision["model"]
            results.append((result, image, technical))
            progress.progress(index / len(uploads))
        st.session_state["live_results"] = results

    live = st.session_state.get("live_results") or []
    if live:
        summary = pd.DataFrame(
            [
                {
                    "Файл": item[0]["name"],
                    "Помещение": item[0]["room_type"],
                    "Q": item[0]["q"],
                    "Решение": item[0]["decision"],
                }
                for item in live
            ]
        )
        st.dataframe(summary, hide_index=True, use_container_width=True)
        render_album([normalize_room(item[0]["room_type"]) for item in live])
        for result, image, technical in live:
            st.divider()
            note_parts = []
            if result.get("seen"):
                note_parts.append("На кадре: " + result["seen"])
            if result.get("defect"):
                note_parts.append("Замечание модели: " + result["defect"])
            note_parts.append("Модель: " + result.get("model", DEFAULT_MODEL))
            render_result(result, image, technical, note=" ".join(note_parts))
