import { RiskMap } from "./Metrics";
import React, { useState } from "react";
import { ArrowLeftRight, ShieldAlert, Siren, IndianRupee } from "lucide-react";
import {
  compact,
  levels,
  colors,
  sum,
  rupees,
  Select,
  Listing,
  count,
} from "./base";
const stats = [
  ["Total transactions", ArrowLeftRight, "#4169ed", (x) => x.length],
  [
    "Flagged transactions",
    ShieldAlert,
    "#e79524",
    (x) => count(x, (e) => e.score >= 70),
  ],
  [
    "Critical alerts",
    Siren,
    "#ee506c",
    (x) => count(x, (e) => e.band === "Critical"),
  ],
  ["Total value", IndianRupee, "#12a589", sum],
];
function path(data, w, h, max) {
  const pts = data.map((x, i) => [
    (i * w) / (data.length - 1),
    h - (x * h) / max,
  ]);
  return pts.reduce((s, [x, y], i) => {
    if (!i) return "M0 " + y;
    const [a, b] = pts[i - 1],
      d = (x - a) * 0.42;
    return (
      s +
      " C " +
      (a + d) +
      " " +
      b +
      ", " +
      (x - d) +
      " " +
      y +
      ", " +
      x +
      " " +
      y
    );
  }, "");
}
function Curve({ values, id, color, w = 96, h = 36, max, fill = true }) {
  const line = path(values, w, h, max || Math.max(...values, 1) * 1.1);
  return (
    <>
      <defs>
        <linearGradient id={id} x1="0" x2="0" y1="0" y2="1">
          <stop
            offset="0%"
            stopColor={color}
            stopOpacity={w > 100 ? 0.24 : 0.2}
          />
          <stop offset="100%" stopColor={color} stopOpacity=".01" />
        </linearGradient>
      </defs>
      {fill && (
        <path
          d={line + " L " + w + " " + h + " L 0 " + h + " Z"}
          fill={"url(#" + id + ")"}
        />
      )}
      <path
        d={line}
        fill="none"
        stroke={color}
        strokeWidth={w > 100 ? 2.65 : 2}
        strokeLinecap="round"
        vectorEffect="non-scaling-stroke"
      />
    </>
  );
}
function group(events, days, now) {
  const n = days === 1 ? 12 : days;
  const gap = (days * 86400) / n;
  return Array.from({ length: n }, (_, i) => {
    const start = now - (n - i) * gap;
    return {
      label: new Date((start + gap) * 1000).toLocaleString(
        "en-GB",
        days === 1
          ? { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }
          : { day: "numeric", month: "short", timeZone: "Asia/Kolkata" },
      ),
      rows: events.filter((e) => e.ts > start && e.ts <= start + gap),
    };
  });
}
function Area({ groups }) {
  const [metric, setMetric] = useState("count"),
    [hover, H] = useState(null);
  const calc = (arr) => (metric === "count" ? arr.length : sum(arr));
  const series = groups.map((g) => calc(g.rows)),
    flagged = groups.map((g) => calc(g.rows.filter((e) => e.score >= 70)));
  const largest = Math.max(...series, 4),
    base = 10 ** Math.floor(Math.log10(largest / 4));
  const max = Math.ceil(largest / 4 / base) * base * 4;
  const format = (v) => (metric === "count" ? v : compact(v));
  const x = (i) => (i * 100) / (series.length - 1) + "%";
  const point = hover !== null && hover < series.length ? hover : null;
  return (
    <section className="panel chart">
      <div className="panelTop">
        <h2>Transaction activity</h2>
        <Select
          label="Chart metric"
          value={metric}
          set={setMetric}
          options={[
            ["count", "Volume"],
            ["value", "Value"],
          ]}
        />
      </div>
      <div className="legend">
        <span>
          <i />
          All transactions
        </span>
        <span>
          <i />
          Flagged
        </span>
      </div>
      <div className={"plot " + metric} onMouseLeave={() => H(null)}>
        {[0, 1, 2, 3, 4].map((i) => (
          <div className="gridLine" style={{ top: i * 25 + "%" }} key={i}>
            <span>{format((max * (4 - i)) / 4)}</span>
          </div>
        ))}
        <svg
          viewBox="0 0 600 180"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <Curve
            values={series}
            w={600}
            h={180}
            max={max}
            color="#4169f1"
            id="all"
          />
          <Curve
            values={flagged}
            w={600}
            h={180}
            max={max}
            color="#f27849"
            id="flag"
          />
        </svg>
        {groups.map((g, i) => (
          <React.Fragment key={i}>
            {i % Math.ceil(series.length / 7) === 0 && (
              <span className="tick" style={{ left: x(i) }}>
                {g.label}
              </span>
            )}
            <button
              className="hover"
              style={{ left: x(i), width: 100 / (series.length - 1) + "%" }}
              aria-label={
                g.label +
                " IST, " +
                format(series[i]) +
                " total, " +
                format(flagged[i]) +
                " flagged"
              }
              onMouseEnter={() => H(i)}
              onFocus={() => H(i)}
              onBlur={() => H(null)}
              onClick={() => H(i)}
            />
          </React.Fragment>
        ))}
        {point !== null && (
          <div className="cursor" style={{ left: x(point) }}>
            <i style={{ top: 100 - (100 * series[point]) / max + "%" }} />
            <div className={"tip " + (point > series.length / 2 ? "left" : "")}>
              <b>{groups[point].label} IST</b>
              <br />
              Total · {format(series[point])}
              <br />
              Flagged · {format(flagged[point])}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
function Donut({ events, go }) {
  const [focus, F] = useState(null);
  let offset = 0;
  const counts = levels.map((l) => count(events, (e) => e.band === l));
  const pct = (i) => (counts[i] * 100) / (events.length || 1);
  return (
    <section className="panel donut">
      <div className="panelTop">
        <h2>Risk distribution</h2>
      </div>
      <div className="ring">
        <svg
          viewBox="0 0 120 120"
          role="img"
          aria-label="Transactions by risk band"
        >
          <circle
            cx="60"
            cy="60"
            r="50"
            fill="none"
            stroke="#f2f4f9"
            strokeWidth="15"
          />
          {levels.map((l, i) => {
            let start = offset;
            offset += pct(i);
            return (
              <circle
                key={l}
                cx="60"
                cy="60"
                r="50"
                fill="none"
                stroke={colors[i]}
                strokeWidth={focus === i ? 18 : 15}
                transform="rotate(-90 60 60)"
                pathLength="100"
                strokeDasharray={
                  Math.max(0, pct(i) - Math.min(0.55, pct(i) / 3)) + " 100"
                }
                strokeDashoffset={-start}
                onMouseEnter={() => F(i)}
                onMouseLeave={() => F(null)}
                onClick={() => go("Transactions", l)}
              />
            );
          })}
        </svg>
        <div>
          <strong>{focus === null ? events.length : counts[focus]}</strong>
          <small>
            {focus === null ? "Transactions" : levels[focus] + " risk"}
          </small>
        </div>
      </div>
      <div className="riskLegend">
        {levels.map((l, i) => (
          <button
            key={l}
            onClick={() => go("Transactions", l)}
            onMouseEnter={() => F(i)}
            onMouseLeave={() => F(null)}
          >
            <i style={{ background: colors[i] }} />
            {l} <b>{pct(i).toFixed(1)}%</b>
          </button>
        ))}
      </div>
    </section>
  );
}
export function Overview({ events, days, now, go, open }) {
  const groups = group(events, +days, now);
  const tiles = stats;
  return (
    <>
      <div className="tiles">
        {tiles.map(([label, Icon, color, calc], i) => {
          const nums = groups.map((g) => calc(g.rows)),
            val = calc(events);
          return (
            <div className="panel tile" key={label} style={{ "--tone": color }}>
              <div>
                <span className="symbol">
                  <Icon size={18} />
                </span>
                {label}
              </div>
              <div>
                <strong title={calc === sum ? rupees(val) : undefined}>
                  {calc === sum ? compact(val) : val.toLocaleString("en-IN")}
                </strong>
                <svg viewBox="0 0 96 36" aria-hidden="true">
                  <Curve
                    color={color}
                    id={"spark" + i}
                    values={nums.map((n) => n - Math.min(...nums) * 0.84)}
                  />
                </svg>
              </div>
            </div>
          );
        })}
      </div>
      <div className="charts">
        <Area groups={groups} />
        <Donut events={events} go={go} />
      </div>
      <RiskMap key={days} events={events} open={open} />
      <Listing events={events} recent open={open} onAll={() => go("Cases")} />
    </>
  );
}
