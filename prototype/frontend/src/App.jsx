import { useEffect, useRef, useState } from "react";
import BeforeAfterSlider from "./BeforeAfterSlider";
import RadarChart from "./RadarChart";

const FACTORS = [
  ["T", "Свет и резкость"],
  ["K", "Ракурс"],
  ["S", "Полнота кадра"],
  ["A", "Внешний вид"],
  ["G", "Готовность"],
];

function averageFactors(items) {
  const result = {};
  for (const [code] of FACTORS) {
    const sum = items.reduce((acc, item) => acc + Number(item.scores_raw?.[code] ?? 0), 0);
    result[code] = items.length ? sum / items.length : 0;
  }
  return result;
}

function formatPrintDate() {
  return new Date().toLocaleDateString("ru-RU", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

const DECISION_LABEL = {
  Допустить: "Можно публиковать",
  Доработать: "Нужна доработка",
  Переснять: "Лучше переснять",
};

function decisionClass(decision) {
  if (decision === "Допустить") return "ok";
  if (decision === "Доработать") return "warn";
  return "bad";
}

function Pill({ decision }) {
  return <span className={`pill ${decisionClass(decision)}`}>{DECISION_LABEL[decision] || decision}</span>;
}

export default function App() {
  const [files, setFiles] = useState([]);
  const [previews, setPreviews] = useState([]);
  const [report, setReport] = useState(null);
  const [active, setActive] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [over, setOver] = useState(false);
  const [copied, setCopied] = useState(false);
  const [enhanced, setEnhanced] = useState({});
  const [compareOn, setCompareOn] = useState(false);
  const [enhancing, setEnhancing] = useState(false);
  const [enhanceError, setEnhanceError] = useState("");
  const enhancedRef = useRef({});

  useEffect(() => {
    enhancedRef.current = enhanced;
  }, [enhanced]);

  useEffect(() => {
    const urls = files.map((file) => URL.createObjectURL(file));
    setPreviews(urls);
    return () => urls.forEach((url) => URL.revokeObjectURL(url));
  }, [files]);

  useEffect(() => {
    return () => {
      Object.values(enhancedRef.current).forEach((url) => URL.revokeObjectURL(url));
    };
  }, []);

  function resetEnhanced() {
    Object.values(enhancedRef.current).forEach((url) => URL.revokeObjectURL(url));
    enhancedRef.current = {};
    setEnhanced({});
    setCompareOn(false);
    setEnhanceError("");
  }

  async function requestEnhance(index) {
    const file = files[index];
    if (!file) return;
    if (enhancedRef.current[index]) {
      setCompareOn(true);
      setEnhanceError("");
      return;
    }
    setEnhancing(true);
    setEnhanceError("");
    const body = new FormData();
    body.append("file", file);
    try {
      const response = await fetch("/api/enhance", { method: "POST", body });
      if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        throw new Error(err.error || "Не удалось улучшить фото");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      setEnhanced((prev) => ({ ...prev, [index]: url }));
      setCompareOn(true);
    } catch (reason) {
      setEnhanceError(reason.message || "Не удалось улучшить фото");
    } finally {
      setEnhancing(false);
    }
  }

  function toggleCompare() {
    if (!photo) return;
    if (compareOn) {
      setCompareOn(false);
      return;
    }
    requestEnhance(photo.index);
  }

  function selectPhoto(index) {
    setActive(index);
    setEnhanceError("");
    if (compareOn && !enhancedRef.current[index]) {
      requestEnhance(index);
    }
  }

  function copyDescription() {
    if (!report) return;
    const text = [report.title, report.description].filter(Boolean).join("\n\n");
    const done = () => {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2200);
    };
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(() => {
        fallbackCopy(text);
        done();
      });
    } else {
      fallbackCopy(text);
      done();
    }
  }

  function fallbackCopy(text) {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    document.body.removeChild(area);
  }

  function exportPdf() {
    window.print();
  }

  function takeFiles(list) {
    const accepted = [...list].filter((file) => /image\/(jpeg|png)/.test(file.type)).slice(0, 12);
    resetEnhanced();
    setFiles(accepted);
    setReport(null);
    setActive(0);
    if (!accepted.length) {
      setError("Нужны фотографии JPG или PNG.");
      return;
    }
    setError(accepted.length === [...list].length ? "" : "Беру только JPG и PNG, не больше 12 снимков.");
  }

  async function analyze() {
    setBusy(true);
    setError("");
    const body = new FormData();
    files.forEach((file) => body.append("files", file));
    try {
      const response = await fetch("/api/analyze", { method: "POST", body });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || payload.detail || "Не удалось получить оценку");
      }
      setReport(payload);
      setActive(payload.photos.find((item) => item.ok)?.index || 0);
      requestAnimationFrame(() => {
        document.getElementById("result")?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    } catch (reason) {
      setError(reason.message || "Сервис оценки не отвечает");
    } finally {
      setBusy(false);
    }
  }

  const ready = report?.photos?.filter((item) => item.ok) || [];
  const photo = ready.find((item) => item.index === active) || ready[0];
  const avgFactors = ready.length ? averageFactors(ready) : null;

  return (
    <div className="page">
      <div className="topline">
        <div className="wrap line">
          <span>Казахстан</span>
          <nav>
            <a href="#how">Как это работает</a>
            <a href="#upload">Оценить квартиру</a>
          </nav>
        </div>
      </div>

      <header className="head">
        <div className="wrap head-row">
          <a className="logo" href="#upload">баспана<span>.kz</span></a>
          <nav className="main-nav">
            <a className="current" href="#upload">Оценка</a>
            <a href="#how">Как проходит</a>
          </nav>
          <a className="head-btn" href="#upload">Оценить квартиру</a>
        </div>
      </header>

      <main>
        <section className="wrap" id="upload">
          <div className="finder">
            <h1>Оценка квартиры по фотографиям</h1>
            <p>Загрузите снимки объекта. Сервис поставит оценку и напишет описание для объявления.</p>
            <div className="finder-row">
              <div
                className={over ? "picker over" : "picker"}
                onDragOver={(event) => {
                  event.preventDefault();
                  setOver(true);
                }}
                onDragLeave={() => setOver(false)}
                onDrop={(event) => {
                  event.preventDefault();
                  setOver(false);
                  takeFiles(event.dataTransfer.files);
                }}
              >
                {files.length === 0 && (
                  <div className="picker-empty">
                    <strong>Перетащите фотографии сюда</strong>
                    <span>Гостиная, кухня, санузел и другие комнаты одной квартиры</span>
                  </div>
                )}
                {files.length > 0 && (
                  <div className="chips">
                    {files.map((file, index) => (
                      <span className="chip" key={`${file.name}-${index}`}>
                        <img src={previews[index]} alt="" />
                        {file.name}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              <div className="finder-actions">
                <label className="file-btn">
                  Выбрать фото
                  <input
                    hidden
                    type="file"
                    accept="image/jpeg,image/png"
                    multiple
                    onChange={(event) => takeFiles(event.target.files)}
                  />
                </label>
                <button className="go" disabled={!files.length || busy} onClick={analyze}>
                  {busy ? "Считаем…" : "Оценить"}
                </button>
              </div>
            </div>
            <p className="fine">JPG или PNG, до 12 фотографий одного объекта.</p>
            {error && <div className="alert">{error}</div>}
          </div>
        </section>

        {report && (
          <section className="wrap result" id="result">
            <div className="print-head">
              <div>
                <strong className="print-brand">баспана<span>.kz</span></strong>
                <span className="print-sub">Отчёт об оценке фотографий жилья</span>
              </div>
              <span className="print-date">{formatPrintDate()}</span>
            </div>

            <article className="offer">
              <div className="gallery">
                <div className={compareOn && enhanced[photo.index] ? "frame comparing" : "frame"}>
                  {compareOn && enhanced[photo.index] ? (
                    <BeforeAfterSlider
                      key={photo.index}
                      beforeSrc={previews[photo.index]}
                      afterSrc={enhanced[photo.index]}
                      alt={photo.room_type || "Фото квартиры"}
                    />
                  ) : (
                    <>
                      <img src={previews[photo.index]} alt={photo.room_type || "Фото квартиры"} />
                      <div className="on-photo">
                        <b>{report.score}</b>
                        <span>из 5</span>
                      </div>
                    </>
                  )}
                </div>

                <div className="frame-tools no-print">
                  <button
                    type="button"
                    className={compareOn ? "btn-compare on" : "btn-compare"}
                    onClick={toggleCompare}
                    disabled={enhancing}
                  >
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                      <circle cx="12" cy="12" r="9" />
                      <path d="M12 3v18" />
                      <path d="M12 7a5 5 0 0 1 0 10" fill="currentColor" opacity="0.25" />
                    </svg>
                    {enhancing
                      ? "Улучшаем кадр…"
                      : compareOn
                        ? "Обычный просмотр"
                        : "Свет и контраст: До / После"}
                  </button>

                  {enhanced[photo.index] && (
                    <a
                      className="btn-download"
                      href={enhanced[photo.index]}
                      download={`улучшенное_${(photo.name || "photo").replace(/\.[^.]+$/, "")}.jpg`}
                    >
                      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                        <polyline points="7 10 12 15 17 10" />
                        <line x1="12" y1="15" x2="12" y2="3" />
                      </svg>
                      Скачать фото
                    </a>
                  )}
                </div>
                {enhanceError && <p className="enhance-err no-print">{enhanceError}</p>}

                {ready.length > 1 && (
                  <div className="thumbs no-print">
                    {ready.map((item) => (
                      <button
                        key={`${item.name}-${item.index}`}
                        className={item.index === photo.index ? "thumb on" : "thumb"}
                        onClick={() => selectPhoto(item.index)}
                        type="button"
                      >
                        <img src={previews[item.index]} alt={item.room_type} />
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <div className="offer-side">
                <p className="crumb">Оценка жилья</p>
                <h2>{report.title || "Квартира"}</h2>
                <div className="score-row">
                  <div className="score">{report.score}<small> из 5</small></div>
                  <Pill decision={report.decision} />
                </div>
                <ul className="facts">
                  <li><span>Фотографий</span><b>{ready.length}</b></li>
                  <li><span>Помещения</span><b>{[...new Set(ready.map((item) => item.room_type))].join(", ")}</b></li>
                </ul>
                <p className="advice">{report.advice}</p>
                {report.missing_rooms?.length > 0 && (
                  <p className="miss">
                    Для полного объявления не хватает: {report.missing_rooms.join(", ")}.
                  </p>
                )}
                {report.warning && <p className="miss">{report.warning}</p>}
                <div className="offer-actions no-print">
                  <button type="button" className="btn-secondary" onClick={exportPdf}>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                      <polyline points="14 2 14 8 20 8" />
                      <line x1="12" y1="18" x2="12" y2="12" />
                      <polyline points="9 15 12 18 15 15" />
                    </svg>
                    Скачать отчёт (PDF)
                  </button>
                </div>
              </div>
            </article>

            <div className="summary-grid">
              <section className="description card-box">
                <div className="section-head">
                  <h2>Описание для объявления</h2>
                  <button
                    type="button"
                    className={copied ? "btn-copy copied no-print" : "btn-copy no-print"}
                    onClick={copyDescription}
                  >
                    {copied ? (
                      <>
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true">
                          <polyline points="20 6 9 17 4 12" />
                        </svg>
                        Скопировано
                      </>
                    ) : (
                      <>
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                          <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                          <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                        </svg>
                        Скопировать
                      </>
                    )}
                  </button>
                </div>
                <p>{report.description}</p>
              </section>

              {avgFactors && photo && (
                <section className="profile-card card-box">
                  <div className="section-head">
                    <h2>Профиль оценки</h2>
                    <span className="profile-sub">
                      {ready.length > 1 ? `Кадр: ${photo.room_type}` : "По 5 показателям"}
                    </span>
                  </div>
                  <RadarChart
                    factors={FACTORS}
                    average={avgFactors}
                    current={photo.scores_raw}
                    currentLabel={photo.room_type}
                    multiple={ready.length > 1}
                  />
                </section>
              )}
            </div>

            <section className="shots">
              <h2>Кадры</h2>
              <div className="shot-grid">
                {ready.map((item) => (
                  <article className="shot" key={`${item.name}-${item.index}`}>
                    <button type="button" className="shot-photo" onClick={() => selectPhoto(item.index)}>
                      <img src={previews[item.index]} alt={item.room_type} />
                      <span className="shot-score">{item.q}</span>
                    </button>
                    <div className="shot-body">
                      <div className="shot-top">
                        <h3>{item.room_type}</h3>
                        <Pill decision={item.decision} />
                      </div>
                      {item.caption && <p>{item.caption}</p>}
                      {item.note && <p className="note">{item.note}</p>}
                      <div className="bars">
                        {FACTORS.map(([code, label]) => (
                          <div className="bar" key={code}>
                            <span>{label}</span>
                            <em>{item.scores[code]}</em>
                            <i><b style={{ width: `${(Number(item.scores_raw[code]) / 5) * 100}%` }} /></i>
                          </div>
                        ))}
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            </section>
          </section>
        )}

        <section className="how" id="how">
          <div className="wrap">
            <h2>Как проходит оценка</h2>
            <div className="steps">
              <article>
                <span>1</span>
                <h3>Загружаете фото</h3>
                <p>Несколько снимков одной квартиры: комнаты, кухня, санузел, коридор.</p>
              </article>
              <article>
                <span>2</span>
                <h3>Получаете оценку</h3>
                <p>Балл от 1 до 5 показывает, готовы ли фотографии к публикации в объявлении.</p>
              </article>
              <article>
                <span>3</span>
                <h3>Забираете описание</h3>
                <p>Текст для карточки: что видно на снимках, какое состояние и какие помещения показаны.</p>
              </article>
            </div>
          </div>
        </section>
      </main>

      <footer>
        <div className="wrap foot">
          <b>баспана.kz</b>
          <span>Оценка фотографий жилья и описание для объявления</span>
        </div>
      </footer>
    </div>
  );
}
