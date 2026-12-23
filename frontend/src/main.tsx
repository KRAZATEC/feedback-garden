import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Sprout,
  Orbit,
  SlidersHorizontal,
  ChartNoAxesColumn,
  Activity,
  GitFork,
  ChartScatter,
  Terminal,
  Settings,
  Play,
  Pause,
  Plus,
  Download,
  Network,
  ChevronRight,
  SkipBack,
  SkipForward,
  Database,
  Square,
} from "lucide-react";
import { Graph, colors, Frame } from "./graph";
import "./style.css";
const pages = [
  "Ecosystem Observatory",
  "Policy Workshop",
  "Exposure Atlas",
  "Evolution Timeline",
  "Intervention Lab",
  "Trade-off Studio",
  "Research Console",
  "Settings",
];
const icons = [
  Orbit,
  SlidersHorizontal,
  ChartNoAxesColumn,
  Activity,
  GitFork,
  ChartScatter,
  Terminal,
  Settings,
];
import { policies, type RunConfig } from "./contracts";
type Config = Omit<RunConfig, "shock"> & {
  shock: number | boolean;
  [k: string]: number | boolean | string | number[];
};
type Job = {
  id: string;
  parent: string;
  start: number;
  tick: number;
  kind: string;
  config: Config;
  status: string;
  error: string;
  runtime: { engine: string };
  hash: string;
};
type Listing = { defaults: Config; bytes: number; jobs: Job[]; engine: string };
type Metric = {
  tick: number;
  topicExposure: number[];
  creatorExposure: number[];
  supply: number[];
  demand: number[];
  cohorts: object[];
  [k: string]: any;
};
type Bench = {
  economy?: boolean;
  summary: {
    retention: number;
    arm: string;
    utility: number;
    hhi: number;
    diversity: number;
    paired: { utility: number[] };
  }[];
  frontier: number[];
  seconds: number;
};
const names: Record<string, string> = {
  ctr: "Click-through rate",
  utility: "Modeled utility",
  baseUtility: "Base-interest utility",
  hhi: "Creator HHI",
  diversity: "Effective topics",
  drift: "Preference drift",
  gini: "Creator Gini",
  survival: "Topic survival",
  retention: "Creator retention",
  tickCost: "Costs paid",
  tickIncome: "Click income",
  credits: "Credit balance",
  activeCreators: "Active creators",
  coverage: "Catalog coverage",
  specialization: "Creator entropy",
  divergence: "Cohort divergence",
};
const fmt = (x: number | null | undefined) => (x == null ? "—" : x.toFixed(3));
const title = (x: string) =>
  x === "oracle" ? "Oracle · privileged" : x[0].toUpperCase() + x.slice(1);
async function api<T>(
  path: string,
  body?: unknown,
  method = body ? "POST" : "GET",
): Promise<T> {
  const r = await fetch("/api/v1/" + path, {
    method,
    headers: { "Content-Type": "application/json", "X-Garden": "studio" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await r.json();
  if (!r.ok) throw Error(data.message || r.statusText);
  return data;
}
function chart(
  series: Metric[],
  k: string,
  color: string,
  second: Metric[] = [],
) {
  const values = [...series, ...second]
    .map((x) => x[k])
    .filter(Number.isFinite);
  const max = Math.max(...values),
    min = Math.min(...values);
  const line = (rows: Metric[], c: string) => (
    <path
      d={rows
        .map((m, i) =>
          m[k] == null
            ? ""
            : (i && rows[i - 1][k] != null ? "L" : "M") +
              (i * 200) / Math.max(series.length - 1, 1) +
              "," +
              (47 - (42 * (m[k] - min)) / (max - min || 1)),
        )
        .join(" ")}
      fill="none"
      stroke={c}
      strokeWidth="1.8"
      vectorEffect="non-scaling-stroke"
    />
  );
  return (
    <svg
      className="chart"
      viewBox="0 0 200 52"
      preserveAspectRatio="none"
      aria-label={names[k] + " over recorded ticks"}
    >
      {line(series, color)}
      {line(second, colors[1])}
    </svg>
  );
}
function Bars({ values, label }: { values: number[]; label: string }) {
  const total = values.reduce((a, b) => a + b, 0);
  return (
    <section>
      <h3>{label}</h3>
      {values.map((v, i) => (
        <div className="bar" key={i}>
          <span>
            {label.startsWith("Creator") ? "C" : "T"}
            {String(i + 1).padStart(2, "0")}
          </span>
          <div>
            <div
              style={{
                width: (100 * v) / (total || 1) + "%",
                background: colors[i % 12],
              }}
            />
          </div>
          <span>{total ? ((100 * v) / total).toFixed(1) + "%" : "—"}</span>
        </div>
      ))}
    </section>
  );
}
function Editor({
  config,
  fork,
  save,
}: {
  config: Config;
  fork?: number;
  save: (x: object) => void;
}) {
  const [draft, set] = useState<Config>({
    ...config,
    shock: fork != null ? false : config.shock,
  });
  const [weights, setW] = useState(config.weights.join(", "));
  function field(k: string, options?: string[]) {
    const val = draft[k],
      update = (v: number | boolean | string) => set({ ...draft, [k]: v });
    return (
      <label key={k}>
        {(
          {
            adaptive: "Adaptive creators",
            economy: "Creator economy",
            capital: "Initial credits per creator",
            fixed_cost: "Fixed cost per tick",
            publish_cost: "Publication cost",
            payout: "Credits per consumption",
            grace: "Grace period (ticks)",
            effort: "Initial effort (%)",
            effort_cost: "Cost at full effort",
            adjust_effort: "Adjust effort after settlement",
            entry_interval: "Replacement interval (0 off)",
            creator_cap: "Items per creator (0 unlimited)",
            skew: "Skewed initial supply",
            shock:
              fork != null
                ? "Force topic 1 next tick"
                : "Supply shock tick (0 off)",
            penalty: "Diversity penalty",
            bonus: "Exposure bonus",
            epsilon: "Exploration probability",
            rho: "Drift strength",
            eta: "Baseline pull",
          } as Record<string, string>
        )[k] || title(k)}
        {options ? (
          <select value={String(val)} onChange={(e) => update(e.target.value)}>
            {options.map((x) => (
              <option key={x} value={x}>
                {title(x)}
              </option>
            ))}
          </select>
        ) : typeof val === "boolean" ? (
          <input
            type="checkbox"
            checked={val}
            onChange={(e) => update(e.target.checked)}
          />
        ) : (
          <input
            type="number"
            step="any"
            required
            value={String(val)}
            onChange={(e) =>
              update(e.target.value === "" ? "" : +e.target.value)
            }
          />
        )}
      </label>
    );
  }
  return (
    <section>
      <h2>
        {fork == null ? "Design an experiment" : "Fork after tick " + fork}
      </h2>
      <p>
        {fork == null
          ? "Up to 300 consumers, 30 creators, 12 topics and 500 ticks. Maximum 600,000 slots."
          : "Warm start from this saved state. The parent stays intact. Changes apply at the next tick."}
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const { policy, behavior, adaptive, epsilon, penalty, bonus, shock } =
            draft;
          save(
            fork != null
              ? {
                  tick: fork,
                  creator_cap: draft.creator_cap,
                  ...(draft.economy
                    ? {
                        payout: draft.payout,
                        fixed_cost: draft.fixed_cost,
                        entry_interval: draft.entry_interval,
                      }
                    : {}),
                  policy,
                  behavior,
                  adaptive,
                  epsilon,
                  penalty,
                  bonus,
                  shock,
                }
              : { ...draft, weights: weights.split(",").map(Number) },
          );
        }}
      >
        <div className="fields">
          {field("policy", policies)}
          {field("behavior", ["fixed", "reinforcement", "satiation"])}
          {(fork == null
            ? "seed users creators topics ticks capacity lifetime concentration arrival theta outside rho eta inertia skew"
            : ""
          )
            .split(" ")
            .filter(Boolean)
            .map((k) => field(k))}
          {[
            "epsilon",
            "penalty",
            "bonus",
            "adaptive",
            "shock",
            "creator_cap",
          ].map((k) => field(k))}
          {fork == null && field("economy")}
          {fork == null && (
            <label>
              Position weights · descending
              <input value={weights} onChange={(e) => setW(e.target.value)} />
            </label>
          )}
        </div>
        {draft.economy && (
          <fieldset>
            <legend>Creator credits · synthetic</legend>
            <p>
              One publication per active creator per tick. Costs use integer
              credits. Consecutive shortfalls trigger exit. Replacements receive
              new identities and initial credits.
            </p>
            <div className="fields">
              {(fork == null
                ? [
                    "capital",
                    "publish_cost",
                    "effort",
                    "effort_cost",
                    "adjust_effort",
                    "grace",
                  ]
                : []
              )
                .concat(["payout", "fixed_cost", "entry_interval"])
                .map((k) => field(k))}
            </div>
          </fieldset>
        )}
        {fork == null && (
          <p>
            Up to{" "}
            {(
              draft.users *
              draft.ticks *
              weights.split(",").length
            ).toLocaleString()}{" "}
            served slots. Rates range from 0 to 1. Drift plus baseline pull
            cannot exceed 1.
          </p>
        )}
        <button className="accent">
          {fork == null ? "Run experiment" : "Create branch"} <ChevronRight />
        </button>
      </form>
    </section>
  );
}
function Inspector({
  f,
  kind,
  index,
  select,
}: {
  f: Frame;
  kind: string;
  index: number;
  select: (k: string, i: number) => void;
}) {
  const [truth, reveal] = useState(false);
  const user = kind === "Consumer",
    s = f.state;
  const e = f.events.find((x) => x.user === index);
  return (
    <section>
      <div className="row">
        <h3>Agent inspector</h3>
        <select
          aria-label="Information"
          value={+truth}
          onChange={(e) => reveal(!!+e.target.value)}
        >
          <option value="0">Observer</option>
          <option value="1">Researcher</option>
        </select>
      </div>
      <div className="row">
        <select
          aria-label="Agent type"
          value={kind}
          onChange={(e) => select(e.target.value, 0)}
        >
          <option>Consumer</option>
          <option>Creator</option>
        </select>
        <select
          aria-label="Agent"
          value={index}
          onChange={(e) => select(kind, +e.target.value)}
        >
          {(user ? s.base : s.strategy).map((_, i) => (
            <option key={i} value={i}>
              #{i + 1}
            </option>
          ))}
        </select>
      </div>
      <p>
        {user
          ? e
            ? "Served IDs " +
              e.items.join(", ") +
              " · " +
              (e.choice < 0 ? "No click" : "Clicked " + e.items[e.choice])
            : "No session"
          : "Publications by topic"}
      </p>
      {!user && truth && s.accounts && (
        <p>
          Creator ID {s.accounts.ids[index]} ·{" "}
          {s.accounts.active[index] ? "active" : "exited"} ·{" "}
          {s.accounts.balance[index]} credits · {s.accounts.effort[index]}%
          effort · {s.accounts.arrears[index]} consecutive shortfalls
        </p>
      )}
      {Object.entries(
        user
          ? {
              Examinations: s.seen[index],
              Clicks: s.hits[index],
              ...(truth
                ? { Base: s.base[index], Current: s.preferences[index] }
                : {}),
            }
          : {
              Items: s.published[index],
              ...(truth ? { Strategy: s.strategy[index] } : {}),
            },
      ).map(([k, v]) => (
        <p key={k}>
          {k}　{v?.map((x) => Number(x.toFixed(3))).join(" · ")}
        </p>
      ))}
    </section>
  );
}
function App() {
  const [page, go] = useState(
    Math.max(0, pages.indexOf(decodeURIComponent(location.hash.slice(1)))),
  );
  const [list, setList] = useState<Listing>(),
    [id, choose] = useState(localStorage.run || ""),
    [error, fail] = useState("");
  const [rows, series] = useState<Metric[]>([]),
    [other, control] = useState<Metric[]>([]),
    [tick, seek] = useState(-1),
    [f, frame] = useState<Frame>(),
    [bench, result] = useState<Bench>();
  const [play, toggle] = useState(false),
    [speed, rate] = useState(1),
    [mode, layer] = useState("Served"),
    [filter, group] = useState(-1),
    [agent, inspect] = useState<[string, number]>(["Consumer", 0]);
  const timer = useRef<number>(0);
  const jobs = list?.jobs || [],
    runs = jobs.filter((j) => j.kind === "simulation"),
    job =
      runs.find((x) => x.id === id) ||
      runs.find((x) => !x.parent && x.config.policy === "diversity") ||
      runs[0],
    c = job?.config;
  const sweep = jobs.find(
    (j) => j.kind === "benchmark" && j.status === "succeeded",
  );
  const latest = job?.tick || 0,
    start = job?.start || 0,
    t = tick < 0 ? latest : Math.min(latest, Math.max(start, tick));
  const m = rows.find((x) => x.tick === t),
    path = "runs/" + job?.id + "/";
  function nav(i: number) {
    go(i);
    location.hash = pages[i];
    toggle(false);
  }
  function select(x: string) {
    localStorage.run = x;
    choose(x);
    seek(-1);
    toggle(false);
    frame(undefined);
    series([]);
    group(-1);
    inspect(["Consumer", 0]);
  }
  async function refresh() {
    const l = await api<Listing>("experiments");
    setList(l);
    return l;
  }
  useEffect(() => {
    let done = false;
    async function poll() {
      let delay = 4000;
      try {
        const l = await refresh();
        if (l.jobs.some((x) => ["queued", "running"].includes(x.status)))
          delay = 450;
      } catch (e) {
        fail(String(e));
        delay = 8000;
      }
      if (!done) timer.current = window.setTimeout(poll, delay);
    }
    poll();
    return () => {
      done = true;
      clearTimeout(timer.current);
    };
  }, []);
  useEffect(() => {
    window.onhashchange = () =>
      go(
        Math.max(0, pages.indexOf(decodeURIComponent(location.hash.slice(1)))),
      );
  }, []);
  useEffect(() => {
    let ok = true;
    if (job) {
      api<Metric[]>(path + "metrics")
        .then((x) => ok && series(x))
        .catch((e) => fail(String(e)));
      if (job.parent)
        api<Metric[]>("runs/" + job.parent + "/metrics")
          .then((x) => ok && control(x))
          .catch((e) => fail(String(e)));
      else control([]);
    }
    return () => {
      ok = false;
    };
  }, [job?.id, latest, jobs.find((j) => j.id === job?.parent)?.tick]);
  useEffect(() => {
    let ok = true;
    if (job)
      api<Frame>(path + "snapshot?tick=" + t)
        .then((x) => ok && frame(x))
        .catch((e) => fail(String(e)));
    return () => {
      ok = false;
    };
  }, [job?.id, t]);
  useEffect(() => {
    if (sweep)
      api<Bench>("artifacts/" + sweep.id)
        .then(result)
        .catch((e) => fail(String(e)));
    else result(undefined);
  }, [sweep?.id]);
  useEffect(() => {
    if (play) {
      const handle = setTimeout(() => {
        if (t >= latest) toggle(false);
        else seek(t + 1);
      }, 650 / speed);
      return () => clearTimeout(handle);
    }
  }, [play, t, speed, latest]);
  async function act(
    url: string,
    body: object = {},
    open = false,
    del = false,
  ) {
    try {
      fail("");
      const j = await api<Job>(
        url,
        del ? undefined : body,
        del ? "DELETE" : "POST",
      );
      await refresh();
      if (open) {
        select(j.id);
        nav(j.parent ? 4 : 0);
      }
      if (del && job?.id === url.split("/")[1].split("?")[0]) select("");
    } catch (e) {
      fail(String(e));
    }
  }
  const buttons = (j: Job) => (
    <>
      {(
        {
          running: j.kind === "benchmark" ? ["cancel"] : ["pause", "cancel"],
          queued: ["cancel"],
          paused: ["resume", "cancel"],
          created: ["start", "cancel"],
        } as Record<string, string[]>
      )[j.status]?.map((a) => (
        <button key={a} onClick={() => act("runs/" + j.id + "/" + a)}>
          {a === "pause" ? <Pause /> : a === "cancel" ? <Square /> : <Play />}
          {title(a)}
        </button>
      ))}
    </>
  );
  const cards = (keys: string) => (
    <div className="cards">
      {keys.split(" ").map((k, i) => (
        <section key={k}>
          <small>{names[k]}</small>
          <div className="row">
            <strong>
              {k === "ctr" && m?.ctr != null
                ? (100 * m.ctr).toFixed(1) + "%"
                : fmt(m?.[k])}
            </strong>
            {chart(
              rows.filter((r) => r.tick <= t),
              k,
              colors[i % 4],
            )}
          </div>
        </section>
      ))}
    </div>
  );
  const controls = job && (
    <div className="row transport">
      <button aria-label="First tick" onClick={() => seek(start)}>
        <SkipBack />
      </button>
      <button
        className="accent"
        aria-label="Play or pause replay"
        onClick={() => {
          if (t === latest) seek(start);
          toggle(!play);
        }}
      >
        {play ? <Pause /> : <Play />}
      </button>
      <input
        aria-label="Replay tick"
        type="range"
        min={start}
        max={latest}
        value={t}
        onChange={(e) => {
          toggle(false);
          seek(+e.target.value);
        }}
      />
      <button aria-label="Latest tick" onClick={() => seek(-1)}>
        <SkipForward />
      </button>
      <b>
        {t} / {latest}
      </b>
      <select
        aria-label="Playback speed"
        value={speed}
        onChange={(e) => rate(+e.target.value)}
      >
        {[0.5, 1, 2, 4].map((x) => (
          <option key={x} value={x}>
            {x}×
          </option>
        ))}
      </select>
    </div>
  );
  const empty = (
    <section>
      <h2>Start with a seeded population</h2>
      <p>Explore 40 synthetic consumers and 8 creators over 30 ticks.</p>
      <button
        className="accent"
        onClick={() => act("experiments?queue=true", {}, true)}
      >
        Run demo
      </button>
    </section>
  );
  const paired = rows.filter((x) => other.some((y) => x.tick === y.tick)),
    aligned = paired.map((x) => other.find((y) => y.tick === x.tick)!);
  return (
    <>
      <aside>
        <div className="brand">
          <Sprout />
          Feedback Garden
        </div>
        {pages.map((x, i) => {
          const Icon = icons[i];
          return (
            <div key={x}>
              {[0, 4, 6].includes(i) && (
                <small>
                  {i === 0 ? "WORKSPACE" : i === 4 ? "EXPERIMENTS" : "SYSTEM"}
                </small>
              )}
              <button
                className={page === i ? "active" : ""}
                onClick={() => nav(i)}
              >
                <Icon />
                {x}
              </button>
            </div>
          );
        })}
        <footer>
          <span className="dot" /> Local workstation
          <p>v0.2　·　Synthetic only</p>
        </footer>
      </aside>
      <main>
        <header>
          <span>
            Laboratory <ChevronRight /> {pages[page]}
          </span>
          <div className="row">
            {job && (
              <select
                aria-label="Active run"
                value={job.id}
                onChange={(e) => select(e.target.value)}
              >
                {runs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {title(j.config.policy)} · {j.id.slice(0, 6)}
                    {j.config.economy ? " · credits" : ""}
                    {j.parent ? " · fork " + j.start : ""}
                  </option>
                ))}
              </select>
            )}
            <button className="accent" onClick={() => nav(1)}>
              <Plus />
              New run
            </button>
          </div>
        </header>
        <article>
          <div className="row heading">
            <div>
              <h1>{pages[page]}</h1>
              <small>
                Synthetic{" "}
                {job
                  ? "· Seed " +
                    c.seed +
                    "　·　" +
                    title(c.policy) +
                    "　·　Tick " +
                    t +
                    " of " +
                    c.ticks +
                    "　·　" +
                    job.status
                  : "recommender ecosystem"}
              </small>
            </div>
            {job && (
              <div className="row">
                {buttons(job)}
                <a href={"/api/v1/artifacts/" + job.id}>
                  <Download /> Export
                </a>
              </div>
            )}
          </div>
          {error && (
            <button className="error" role="alert" onClick={() => fail("")}>
              {error}　×
            </button>
          )}
          {job?.error && <p className="error">{job.error}</p>}
          {!list ? (
            <p>Connecting to local laboratory…</p>
          ) : page === 1 ? (
            <Editor
              key={job?.id}
              config={{ ...list.defaults, ...c }}
              save={(x) => act("experiments?queue=true", x, true)}
            />
          ) : page === 7 ? (
            <>
              <section>
                <h2>
                  <Database /> Local storage · {(list.bytes / 1e6).toFixed(2)}{" "}
                  MB
                </h2>
                <p>
                  SQLite · 2 GB file limit · up to 8 queued or running jobs ·
                  seeds 0–2147483647
                </p>
                {jobs.map((j) => (
                  <div className="record row" key={j.id}>
                    <span>
                      {j.kind} · {j.id} · {j.status} {j.error}
                    </span>
                    {buttons(j)}
                    <button
                      onClick={() =>
                        confirm(
                          "Permanently delete " + j.id + " and its records?",
                        ) &&
                        act(
                          "runs/" + j.id + "?confirm=" + j.id,
                          {},
                          false,
                          true,
                        )
                      }
                    >
                      Delete
                    </button>
                  </div>
                ))}
              </section>
              <pre>{JSON.stringify(job?.runtime, null, 2)}</pre>
            </>
          ) : page === 5 || page === 6 ? (
            <>
              <section>
                <h2>GARDEN-BENCH</h2>
                <p>
                  Five matched training seeds · 36 arms · 30 ticks. Fixed,
                  reinforcing and satiating preferences with fixed or adaptive
                  supply. Oracle receives privileged utility.
                </p>
                <button className="accent" onClick={() => act("benchmarks")}>
                  Run benchmark
                </button>
                <button onClick={() => act("benchmarks?economy=true")}>
                  Run with creator economy
                </button>
                {jobs
                  .filter((x) => x.kind === "benchmark")
                  .map((j) => (
                    <div className="record row" key={j.id}>
                      {j.id} ·{" "}
                      {j.config.economy ? "Credits" : "Fixed population"} ·{" "}
                      {j.status} {j.error}
                      {buttons(j)}
                      {j.status === "succeeded" && (
                        <a href={"/api/v1/artifacts/" + j.id}>
                          Raw JSON <Download />
                        </a>
                      )}
                    </div>
                  ))}
              </section>
              {page === 5 && bench && (
                <section>
                  <h2>Utility vs. effective topics</h2>
                  <p>
                    Amber points are nondominated across higher utility,
                    diversity, retention and lower creator HHI. Hover for the
                    arm. Latest completed sweep ·{" "}
                    {bench.economy ? "Creator economy" : "Fixed population"} ·{" "}
                    {bench.seconds.toFixed(1)} s
                  </p>
                  <svg viewBox="0 0 660 230">
                    <path d="M40 10V200H640" stroke="#748b94" fill="none" />
                    <g fill="#acc0cc" fontSize="12">
                      <text x="4" y="16">
                        1.0
                      </text>
                      <text x="9" y="200">
                        0
                      </text>
                      {[1, 2, 3, 4].map((i) => (
                        <text key={i} x={40 + i * 145} y="220">
                          {i}
                        </text>
                      ))}
                    </g>
                    {bench.summary.map((x, i) => (
                      <circle
                        key={i}
                        cx={40 + x.diversity * 145}
                        cy={200 - x.utility * 190}
                        r="5"
                        fill={
                          bench.frontier.includes(i) ? colors[1] : colors[0]
                        }
                        opacity=".8"
                      >
                        <title>{x.arm}</title>
                      </circle>
                    ))}
                  </svg>
                  <p>
                    Paired utility difference vs popularity, 95% t interval over
                    seeds
                  </p>
                  <table>
                    <thead>
                      <tr>
                        <th>Arm</th>
                        <th>Utility</th>
                        <th>HHI</th>
                        <th>Retention</th>
                        <th>Low / Δ / High</th>
                      </tr>
                    </thead>
                    <tbody>
                      {bench.summary.map((x) => (
                        <tr key={x.arm}>
                          <td>{x.arm}</td>
                          <td>{fmt(x.utility)}</td>
                          <td>{fmt(x.hhi)}</td>
                          <td>{fmt(x.retention)}</td>
                          <td>{x.paired.utility.map(fmt).join(" / ")}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              )}
              {page === 6 && (
                <section>
                  <h2>Run manifest</h2>
                  <p>
                    CTR and realized utility use nonempty sessions. Outside
                    choices contribute zero. Base utility freezes initial
                    preferences. HHI sums squared shares of expected position
                    exposure. Effective topics use the exponential of
                    served-topic entropy. All metrics are per tick unless
                    cumulative counts are shown. Undefined ratios appear as —.
                    Results apply only to these simulated rules.
                  </p>
                  <pre>{JSON.stringify(job, null, 2)}</pre>
                </section>
              )}
            </>
          ) : !job ? (
            empty
          ) : page === 0 ? (
            <>
              {cards("ctr utility diversity hhi")}
              <div className="split">
                <section className="network">
                  <div className="row toolbar">
                    <h3>
                      <Network /> Ecosystem map
                    </h3>
                    <select
                      aria-label="Cohort"
                      value={filter}
                      onChange={(e) => group(+e.target.value)}
                    >
                      <option value="-1">All cohorts</option>
                      {colors.slice(0, c.topics).map((_, i) => (
                        <option key={i} value={i}>
                          Cohort {i + 1}
                        </option>
                      ))}
                    </select>
                    <select
                      aria-label="Edges"
                      value={mode}
                      onChange={(e) => layer(e.target.value)}
                    >
                      {["Served", "Examined", "Consumed"].map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                    </select>
                  </div>
                  {f?.state.tick === t && (
                    <Graph
                      frame={f}
                      n={c.topics}
                      select={(k, i) => inspect([k, i])}
                      filter={filter}
                      mode={mode}
                    />
                  )}
                  {controls}
                </section>
                <div>
                  {m && (
                    <Bars values={m.topicExposure} label="Topic exposure" />
                  )}
                  {f?.state.tick === t && (
                    <Inspector
                      f={f}
                      kind={agent[0]}
                      index={agent[1]}
                      select={(k, i) => inspect([k, i])}
                    />
                  )}
                </div>
              </div>
              <p>
                All {c.users} consumers · {c.creators} creator slots ·{" "}
                {m?.candidates ?? 0} eligible items · Full tick paths, cohort
                filter applies to map only. Click a node to inspect.
              </p>
            </>
          ) : page === 4 ? (
            <>
              {controls}
              {job.parent && (
                <section>
                  <h2>Matched paths · {job.parent}</h2>
                  <p>
                    Teal control · Amber branch · {paired.length} shared
                    post-fork ticks. Values show the last aligned tick.
                  </p>
                  <div className="fields">
                    {[
                      "utility",
                      "baseUtility",
                      "hhi",
                      "diversity",
                      "retention",
                      ...(c.economy ? ["credits"] : []),
                    ].map((k) => (
                      <div key={k}>
                        {names[k]}　{fmt(aligned.at(-1)?.[k])} →{" "}
                        {fmt(paired.at(-1)?.[k])}
                        {chart(aligned, k, colors[0], paired)}
                      </div>
                    ))}
                  </div>
                </section>
              )}
              {job.runtime.engine !== list.engine ? (
                <section>
                  Archived engine revision. Replay and export remain available.
                  Use New run to start with these settings on the current
                  engine.
                </section>
              ) : t < c.ticks ? (
                <Editor
                  key={job.id + t}
                  config={c}
                  fork={t}
                  save={(x) => act(path + "fork", x, true)}
                />
              ) : (
                <section>
                  Select an earlier tick to branch.{" "}
                  <button
                    onClick={() => seek(Math.floor((start + latest) / 2))}
                  >
                    Select midpoint
                  </button>
                </section>
              )}
            </>
          ) : (
            <>
              {controls}
              {!m ? (
                <p>No metrics at the initial checkpoint.</p>
              ) : page === 2 ? (
                <>
                  {cards("hhi gini diversity coverage")}
                  <div className="fields">
                    <Bars label="Creator exposure" values={m.creatorExposure} />
                    <Bars label="Topic exposure" values={m.topicExposure} />
                  </div>
                  <section>
                    <h3>Session evidence</h3>
                    <p>
                      {m.served} served · {fmt(m.weighted)} expected exposure ·{" "}
                      {m.examined} examined · {m.consumed} consumed /{" "}
                      {m.sessions} offered sessions · {m.empty} empty ·{" "}
                      {m.capFallbacks ?? 0} creator cap relaxations
                    </p>
                    <pre>
                      {JSON.stringify(
                        f?.state.tick === t ? f.events : [],
                        null,
                        2,
                      )}
                    </pre>
                  </section>
                </>
              ) : (
                <>
                  {cards("drift survival retention specialization")}
                  {c.economy && (
                    <>
                      {cards("activeCreators credits tickIncome tickCost")}
                      <section>
                        <h2>Creator ledger</h2>
                        <p>
                          Through tick {t} · {m.injected} injected + {m.earned}{" "}
                          earned − {m.spent} paid = {m.credits} credits. Unpaid
                          costs of {m.unpaid} were written off.
                        </p>
                        <p>
                          {m.entries} replacement entries · {m.exits} exits ·{" "}
                          {m.empty} empty sessions this tick. Retention counts
                          original creators only.
                        </p>
                        {f?.state.tick === t && f.state.accounts && (
                          <table>
                            <thead>
                              <tr>
                                {[
                                  "Creator ID",
                                  "Status",
                                  "Effort",
                                  "Opening",
                                  "Income",
                                  "Paid",
                                  "Unpaid",
                                  "Closing",
                                ].map((x) => (
                                  <th key={x}>{x}</th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {f.state.accounts.journal.map((r) => (
                                <tr key={r.creator}>
                                  <td>{r.creator}</td>
                                  <td>
                                    {r.entry ? "Entered " : ""}
                                    {r.exit ? "Exited" : "Active"}
                                  </td>
                                  <td>{r.effort}%</td>
                                  <td>{r.opening}</td>
                                  <td>{r.income}</td>
                                  <td>{r.paid}</td>
                                  <td>{r.unpaid}</td>
                                  <td>{r.closing}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        )}
                        {!m.candidates && (
                          <p>
                            No active catalog. CTR and utility per offered
                            session are undefined.
                          </p>
                        )}
                      </section>
                    </>
                  )}
                  <div className="fields">
                    <Bars label="Supply · active catalog" values={m.supply} />
                    <Bars label="Demand · consumed" values={m.demand} />
                  </div>
                  <section>
                    <h3>Cohort divergence · {fmt(m.divergence)}</h3>
                    <pre>{JSON.stringify(m.cohorts, null, 2)}</pre>
                  </section>
                </>
              )}
            </>
          )}
        </article>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
