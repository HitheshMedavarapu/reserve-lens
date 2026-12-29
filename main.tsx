import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Point = { date: string; tvl: number; apy: number };
type Report = {
  market: {
    history: Point[];
    cash: number;
    supply: number;
    block: number;
    observed: string;
  };
  archive: string;
  status: string;
  summary: string;
  source: string;
  buffer: number;
  change: number;
};
const money = (v: number) => "$" + (v / 1e6).toFixed(1) + "M";
function Dashboard() {
  const [live, mode] = useState(false),
    [data, set] = useState<Report>(),
    [error, fail] = useState(false);
  const [metric, select] = useState<"tvl" | "apy">("tvl"),
    [day, hover] = useState<number>();
  const [outflow, redeem] = useState(15),
    [shock, stress] = useState(25);
  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const r = await fetch("/api/report?live=" + live);
        if (!r.ok) throw Error();
        const d = await r.json();
        if (active) {
          set(d);
          fail(false);
        }
      } catch {
        if (active) fail(true);
      }
    }
    set(undefined);
    fail(false);
    load();
    const timer = live ? setInterval(load, 305000) : undefined;
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [live]);
  const m = data?.market,
    h = m?.history,
    last = h?.at(-1);
  const values = h?.map((p) => p[metric]) ?? [],
    low = Math.min(...values),
    high = Math.max(...values);
  const x = (i: number) => (600 * i) / Math.max(1, values.length - 1);
  const y = (v: number) => 175 - (160 * (v - low)) / (high - low || 1);
  const points = values.map((v, i) => x(i) + "," + y(v)).join(" ");
  const index = day ?? values.length - 1;
  const fmt = metric === "tvl" ? money : (v: number) => v.toFixed(2) + "%";
  const gap = m ? m.cash - (m.supply * outflow) / 100 : 0,
    hf = (1.6 * (100 - shock)) / 100;
  return (
    <main>
      <header>
        <strong>
          <b>◈</b> Reserve Lens
        </strong>
        <div>
          {["Snapshot", "Live"].map((s, i) => (
            <button
              key={s}
              aria-pressed={live === !!i}
              onClick={() => mode(!!i)}
            >
              {s}
            </button>
          ))}
        </div>
      </header>
      <small>ETHEREUM　 /　 AAVE V3　 /　 MODEL VAULT</small>
      <h1>
        USDC reserve <em>{data?.status}</em>
      </h1>
      {error ? (
        <p role="alert">
          Refresh failed. Check the API or select Snapshot.{" "}
          {data && "Showing previous data."}
        </p>
      ) : (
        !data && <p>Reading market data…</p>
      )}
      {data && m && h && last && (
        <>
          <footer>
            {live ? "Live · 5 min cache" : "Saved snapshot"} · Block{" "}
            {m.block.toLocaleString()} · {new Date(m.observed).toUTCString()}
          </footer>
          <section>
            {[
              [
                "Pool TVL",
                money(last.tvl),
                data.change.toFixed(1) + "% over 7 intervals",
              ],
              ["Supply APY", fmtRate(last.apy), "DeFiLlama · " + last.date],
              ["Idle USDC", money(m.cash), "at $1 per USDC"],
              [
                "Cash coverage",
                fmtRate(data.buffer),
                money(m.supply) + " supplied",
              ],
            ].map(([label, value, note]) => (
              <article key={label}>
                {label}
                <h2>{value}</h2>
                {note}
              </article>
            ))}
          </section>
          <section className="split">
            <article>
              <header>
                <strong>Market history</strong>
                <div>
                  {(["tvl", "apy"] as const).map((k) => (
                    <button
                      key={k}
                      aria-pressed={metric === k}
                      onClick={() => select(k)}
                    >
                      {k.toUpperCase()}
                    </button>
                  ))}
                </div>
              </header>
              {h[index].date}　<b>{fmt(values[index])}</b>
              <svg
                viewBox="0 0 600 190"
                role="img"
                aria-label={
                  "Market history from " + fmt(low) + " to " + fmt(high)
                }
                onPointerLeave={() => hover(undefined)}
                onPointerMove={(e) => {
                  const r = e.currentTarget.getBoundingClientRect();
                  hover(
                    Math.max(
                      0,
                      Math.min(
                        h.length - 1,
                        Math.round(
                          ((e.clientX - r.left) / r.width) * (h.length - 1),
                        ),
                      ),
                    ),
                  );
                }}
              >
                <defs>
                  <linearGradient id="fade" x2="0" y2="1">
                    <stop stopColor="#26cead" stopOpacity=".35" />
                    <stop offset="1" stopColor="#26cead" stopOpacity="0" />
                  </linearGradient>
                </defs>
                {[15, 95, 175].map((y) => (
                  <path
                    key={y}
                    d={"M0 " + y + "H600"}
                    stroke="#2c3946"
                    strokeDasharray="5 6"
                  />
                ))}
                <polygon
                  points={"0,190 " + points + " 600,190"}
                  fill="url(#fade)"
                />
                <polyline
                  points={points}
                  fill="none"
                  stroke="#5de8c6"
                  strokeWidth="3"
                />
                <circle
                  cx={x(index)}
                  cy={y(values[index])}
                  r="5"
                  fill="white"
                />
              </svg>
              <footer>
                {h[0].date}
                <span>{last.date}</span>
              </footer>
            </article>
            <article>
              <small>RISK BRIEF　 /　 {data.source}</small>
              <p>{data.summary}</p>Watch below 15% coverage or after a 20% TVL
              decline. Critical below 5% coverage.
            </article>
          </section>
          <section>
            <article>
              <strong>Withdrawal stress</strong>
              <label>
                Deposits redeemed · {outflow}%
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={outflow}
                  onChange={(e) => redeem(+e.target.value)}
                />
              </label>
              <strong className={gap < 0 ? "warn" : ""}>
                {money(Math.abs(gap))} {gap < 0 ? "shortfall" : "remaining"}
              </strong>
              Assumes no repayments or new deposits.
            </article>
            <article>
              <strong>Borrower stress · hypothetical</strong>
              <label>
                Collateral price drop · {shock}%
                <input
                  type="range"
                  min="0"
                  max="80"
                  value={shock}
                  onChange={(e) => stress(+e.target.value)}
                />
              </label>
              <strong className={hf < 1 ? "warn" : ""}>
                {hf.toFixed(3)} health factor ·{" "}
                {hf < 1 ? "below" : "at or above"} 1
              </strong>
              $100k collateral · 80% threshold · $50k fixed debt
            </article>
          </section>
          <footer>
            Illustrative scenarios · No wallet connected · Live archive{" "}
            {data.archive}
          </footer>
        </>
      )}
    </main>
  );
}
function fmtRate(n: number) {
  return n.toFixed(2) + "%";
}
createRoot(document.getElementById("root")!).render(<Dashboard />);
