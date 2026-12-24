// A line chart over the ticks, with a crosshair that reads the values.

import { useId, type PointerEvent } from "react";
import { useI18n } from "../i18n/index.ts";
import { axis, marks } from "../stats.ts";

export interface Line { name: string; color: string; values: number[]; faded?: boolean }

const LEFT = 54, RIGHT = 12, TOP = 10, BOTTOM = 32;

/** `at` is where the pointer is, from 0 to 1 along the time: the charts of a page share it. */
export function Chart({ title, note, ticks, lines, digits, area = false, width = 640, height = 232, level = 2, at, onPoint }: {
  title: string; note?: string; ticks: number[]; lines: Line[]; digits: number; area?: boolean; width?: number; height?: number; level?: 2 | 3;
  at: number | null; onPoint: (at: number | null) => void;
}) {
  const { t, number } = useI18n(), id = useId();
  const Heading = level === 2 ? "h2" : "h3";
  const right = width - RIGHT, bottom = height - BOTTOM, from = ticks[0]!, to = ticks.at(-1)!;
  const grid = axis(Math.max(...lines.flatMap((l) => l.values)), digits === 0), top = grid.at(-1)!, step = grid[1]!;
  const x = (tick: number) => LEFT + ((tick - from) / Math.max(to - from, 1)) * (right - LEFT);
  const y = (value: number) => bottom - (value / top) * (bottom - TOP);
  // the measure closest to the pointer, or the last one
  const target = at === null ? to : from + at * (to - from);
  const k = ticks.reduce((best, tick, j) => (Math.abs(tick - target) < Math.abs(ticks[best]! - target) ? j : best), 0);
  const decimals = Number.isInteger(step) ? 0 : Number.isInteger(step * 10) ? 1 : Number.isInteger(Math.round(step * 1e6) / 1e4) ? 2 : 3;
  const move = (e: PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect(), place = ((e.clientX - box.left) / box.width) * width;
    onPoint(Math.min(1, Math.max(0, (place - LEFT) / (right - LEFT))));
  };
  return (
    <section className="card chart" aria-labelledby={id}>
      <Heading id={id}>{title}{note && <small>{note}</small>}</Heading>
      <div className="legend">
        {lines.map((l, j) => (
          <span key={j} style={l.faded ? { opacity: 0.4 } : undefined}><i style={{ background: l.color }} />{l.name} <b>{number(l.values[k]!, digits)}</b></span>
        ))}
        {at !== null && <span className="muted">{t.atTick(number(ticks[k]!))}</span>}
      </div>
      <svg role="img" aria-label={t.stats.overTime(title)} viewBox={`0 0 ${width} ${height}`} onPointerMove={move} onPointerLeave={() => onPoint(null)}>
        {grid.map((v) => (
          <g key={v}><path d={`M${LEFT} ${y(v)}H${right}`} className="grid" /><text x={LEFT - 10} y={y(v) + 4} textAnchor="end">{number(v, decimals)}</text></g>
        ))}
        {marks(from, to, width < 500 ? 3 : 5).map((tick) => <text key={tick} x={Math.min(width - 26, x(tick))} y={height - 8} textAnchor="middle">{number(tick)}</text>)}
        {at !== null && <path d={`M${x(ticks[k]!)} ${TOP}V${bottom}`} className="crosshair" />}
        {lines.map((l, j) => {
          const d = "M" + l.values.map((v, i) => `${x(ticks[i]!).toFixed(1)} ${y(v).toFixed(1)}`).join("L");
          return (
            <g key={j} opacity={l.faded ? 0.18 : 1}>
              {area && <path d={`${d}L${x(to)} ${bottom}L${x(from)} ${bottom}Z`} fill={l.color} fillOpacity="0.1" />}
              <path d={d} className="line" stroke={l.color} />
              <circle cx={x(ticks[k]!)} cy={y(l.values[k]!)} r="4.5" fill={l.color} />
            </g>
          );
        })}
      </svg>
    </section>
  );
}
