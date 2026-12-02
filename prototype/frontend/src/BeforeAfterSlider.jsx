import { useState } from "react";

export default function BeforeAfterSlider({ beforeSrc, afterSrc, alt }) {
  const [pos, setPos] = useState(50);

  return (
    <div className="compare-frame">
      <img src={beforeSrc} alt={alt} className="compare-img" draggable="false" />
      <img
        src={afterSrc}
        alt={`${alt} — улучшенная версия`}
        className="compare-img compare-after"
        style={{ clipPath: `inset(0 0 0 ${pos}%)` }}
        draggable="false"
      />

      <span className="compare-tag compare-tag-left">Было</span>
      <span className="compare-tag compare-tag-right">Стало</span>

      <div className="compare-divider" style={{ left: `${pos}%` }} aria-hidden="true">
        <span className="compare-handle">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4">
            <polyline points="9 6 3 12 9 18" />
            <polyline points="15 6 21 12 15 18" />
          </svg>
        </span>
      </div>

      <input
        type="range"
        min="0"
        max="100"
        value={pos}
        onChange={(event) => setPos(Number(event.target.value))}
        className="compare-range"
        aria-label="Сравнение оригинала и улучшенного фото"
      />
    </div>
  );
}
