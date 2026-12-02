const CX = 210;
const CY = 156;
const R = 90;
const LEVELS = [1, 2, 3, 4, 5];

const LABEL_POS = [
  { x: 210, y: 24, anchor: "middle" },
  { x: 314, y: 120, anchor: "start" },
  { x: 284, y: 252, anchor: "middle" },
  { x: 136, y: 252, anchor: "middle" },
  { x: 106, y: 120, anchor: "end" },
];

function pointAt(index, value) {
  const angle = -Math.PI / 2 + (index * 2 * Math.PI) / 5;
  const dist = (Math.max(0, Math.min(5, value)) / 5) * R;
  return [CX + Math.cos(angle) * dist, CY + Math.sin(angle) * dist];
}

function polygonPoints(values) {
  return values
    .map((val, idx) => pointAt(idx, val).map((n) => n.toFixed(1)).join(","))
    .join(" ");
}

function fmtRu(num) {
  return Number(num).toFixed(1).replace(".", ",");
}

export default function RadarChart({ factors, average, current, currentLabel, multiple }) {
  const avgValues = factors.map(([code]) => Number(average[code] ?? 0));
  const curValues = factors.map(([code]) => Number(current[code] ?? 0));
  const primaryValues = multiple ? curValues : avgValues;

  return (
    <div className="radar-wrap">
      <svg
        className="radar-svg"
        viewBox="0 0 420 292"
        role="img"
        aria-label="Профиль оценки по пяти факторам"
      >
        {LEVELS.map((level) => (
          <polygon
            key={level}
            points={polygonPoints([level, level, level, level, level])}
            className={level === 4 ? "radar-ring radar-ring-ref" : "radar-ring"}
          />
        ))}

        {factors.map(([code], idx) => {
          const [x, y] = pointAt(idx, 5);
          return <line key={code} x1={CX} y1={CY} x2={x} y2={y} className="radar-axis" />;
        })}

        {[2, 4, 5].map((level) => {
          const [, y] = pointAt(0, level);
          return (
            <text key={level} x={CX + 5} y={y + 4} className="radar-tick">
              {level}
            </text>
          );
        })}

        {multiple && (
          <polygon points={polygonPoints(avgValues)} className="radar-area-avg" />
        )}

        <polygon points={polygonPoints(primaryValues)} className="radar-area-main" />

        {primaryValues.map((val, idx) => {
          const [x, y] = pointAt(idx, val);
          return <circle key={idx} cx={x} cy={y} r="4.2" className="radar-dot" />;
        })}

        {factors.map(([code, label], idx) => {
          const pos = LABEL_POS[idx];
          const val = primaryValues[idx];
          return (
            <g key={code}>
              <text x={pos.x} y={pos.y} textAnchor={pos.anchor} className="radar-label">
                {label}
              </text>
              <text x={pos.x} y={pos.y + 16} textAnchor={pos.anchor} className="radar-val">
                {fmtRu(val)}
              </text>
            </g>
          );
        })}
      </svg>

      {multiple && (
        <div className="radar-legend">
          <span>
            <i className="leg-dot leg-main" />
            Выбранный кадр{currentLabel ? ` (${currentLabel})` : ""}
          </span>
          <span>
            <i className="leg-dot leg-avg" />
            В среднем по квартире
          </span>
        </div>
      )}
    </div>
  );
}
