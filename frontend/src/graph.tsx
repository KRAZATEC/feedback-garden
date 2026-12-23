import { useState } from "react";
import { Minus, Plus, Scan } from "lucide-react";
export const colors = [
  "#57e6bf",
  "#ffbd69",
  "#ac98ff",
  "#61c2fa",
  "#ff8793",
  "#d7ed76",
  "#e891e6",
  "#78b49c",
  "#d58f61",
  "#879bdd",
  "#a8c7d5",
  "#c8b699",
];
export type EventRow = {
  user: number;
  items: number[];
  choice: number;
  examined: boolean[];
  utility: number;
  base: number;
};
export type Frame = {
  events: EventRow[];
  state: {
    accounts?: {
      ids: number[];
      active: boolean[];
      balance: number[];
      born: number[];
      effort: number[];
      arrears: number[];
      journal: {
        creator: number;
        entry: boolean;
        exit: boolean;
        income: number;
        paid: number;
        unpaid: number;
        opening: number;
        closing: number;
        effort: number;
      }[];
    };
    tick: number;
    catalog: number[][];
    base: number[][];
    preferences: number[][];
    strategy: number[][];
    hits: number[][];
    seen: number[][];
    published: number[][];
    cohort: number[];
  };
};
type Point = [number, number];
export function Graph({
  frame,
  n,
  select,
  filter,
  mode,
}: {
  frame: Frame;
  n: number;
  select: (kind: string, id: number) => void;
  filter: number;
  mode: string;
}) {
  const [zoom, set] = useState(1);
  const s = frame.state;
  const items = new Map(s.catalog.map((i) => [i[0], i]));
  const center = (i: number): Point => {
    const a = ((i + 0.5) * 2 * Math.PI) / n + Math.PI;
    return [360 + Math.cos(a) * 222, 232 + Math.sin(a) * 136];
  };
  const members = Array.from({ length: n }, () => 0);
  const users = s.cohort.map((g) => {
    const j = members[g]++,
      a = j * 2.4 + g,
      r = (52 + Math.sqrt(j) * 18) * Math.min(1, Math.sqrt(4 / n));
    const [x, y] = center(g);
    return [x + r * Math.cos(a), y + r * 0.84 * Math.sin(a)] as Point;
  });
  const creators = s.strategy.map((_, i): Point => {
    let a = (2 * Math.PI * (i + 0.5)) / s.strategy.length;
    return [360 + 85 * Math.cos(a), 232 + 84 * Math.sin(a)];
  });
  const edges: { a: Point; b: Point; c: string; click: boolean }[] = [];
  for (const e of frame.events) {
    if (filter >= 0 && s.cohort[e.user] !== filter) continue;
    e.items.forEach((item, j) => {
      let click = j === e.choice;
      if (
        (mode === "Consumed" && !click) ||
        (mode === "Examined" && !e.examined[j])
      )
        return;
      const [, owner, g] = items.get(item)!;
      edges.push(
        { a: users[e.user], b: center(g), c: colors[g], click },
        { a: center(g), b: creators[owner], c: colors[g], click },
      );
    });
  }
  return (
    <div className="map">
      <svg
        viewBox="0 0 720 464"
        role="img"
        aria-label="Observed paths from consumers through topics to creators"
      >
        <g
          transform={
            "translate(360 232) scale(" + zoom + ") translate(-360 -232)"
          }
        >
          {colors.slice(0, n).map((c, i) => {
            let [x, y] = center(i);
            return (
              <g key={i}>
                <defs>
                  <radialGradient id={"halo" + i}>
                    <stop stopColor={c} stopOpacity=".17" />
                    <stop offset="1" stopColor={c} stopOpacity="0" />
                  </radialGradient>
                </defs>
                <circle cx={x} cy={y} r="133" fill={"url(#halo" + i + ")"} />
                <circle
                  cx={x}
                  cy={y}
                  r="79"
                  stroke={c}
                  strokeOpacity=".18"
                  strokeDasharray="2 6"
                  fill="none"
                />
              </g>
            );
          })}
          {edges.map(({ a, b, c, click }, i) => (
            <path
              key={i}
              d={
                "M" +
                a +
                " Q" +
                [
                  (a[0] + b[0]) / 2 + (b[1] - a[1]) * 0.16,
                  (a[1] + b[1]) / 2 - (b[0] - a[0]) * 0.16,
                ] +
                " " +
                b
              }
              stroke={c}
              strokeWidth={click ? 1.55 : 0.9}
              fill="none"
              opacity={click ? 0.55 : 0.16}
            />
          ))}
          {users.map(([x, y], i) =>
            filter < 0 || filter === s.cohort[i] ? (
              <circle
                className="node"
                onClick={() => select("Consumer", i)}
                key={i}
                cx={x}
                cy={y}
                r={users.length > 100 ? 3.5 : 6}
                fill={colors[s.cohort[i]]}
                stroke="#0c1418"
                strokeWidth="2"
              >
                <title>Consumer {i + 1}</title>
              </circle>
            ) : null,
          )}
          {creators.map(([x, y], i) => (
            <rect
              className="node"
              key={i}
              onClick={() => select("Creator", i)}
              x={x - 6}
              y={y - 6}
              width="12"
              height="12"
              rx="3"
              transform={"rotate(45 " + x + " " + y + ")"}
              stroke="#14191c"
              strokeWidth="2"
              fill="#f4e8cd"
              opacity={s.accounts && !s.accounts.active[i] ? 0.3 : 1}
            >
              <title>
                Creator slot {i + 1} · ID {s.accounts?.ids[i] ?? i}
              </title>
            </rect>
          ))}
          {colors.slice(0, n).map((c, i) => {
            const [x, y] = center(i);
            return (
              <g key={i} transform={"translate(" + x + " " + y + ")"}>
                <circle r="25" stroke={c} fill="#101a20" />
                <circle r="20" fill={c} opacity=".2" />
                <text
                  textAnchor="middle"
                  y="5"
                  fontSize="15"
                  fontWeight="bold"
                  fill={c}
                >
                  T{String(i + 1).padStart(2, "0")}
                </text>
              </g>
            );
          })}
        </g>
      </svg>
      <div className="zoom">
        <button
          aria-label="Zoom in"
          onClick={() => set(Math.min(2, zoom + 0.2))}
        >
          <Plus />
        </button>
        <button
          aria-label="Zoom out"
          onClick={() => set(Math.max(0.6, zoom - 0.2))}
        >
          <Minus />
        </button>
        <button aria-label="Reset zoom" onClick={() => set(1)}>
          <Scan />
        </button>
      </div>
      <small className="legend">
        ◉ Topic　 ● Consumer (cohort)　 ◆ Creator　 ━ Consumed path
      </small>
    </div>
  );
}
