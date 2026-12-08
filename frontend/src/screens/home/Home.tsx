import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getEstimate } from "../../api/endpoints";
import type { Estimate } from "../../api/types";
import Disclaimer from "../../components/Disclaimer";
import ErrorMessage from "../../components/ErrorMessage";
import { formatMg } from "../../lib/format";
import { formatTime, formatTimeWithDay } from "../../lib/time";
import CurveChart from "./CurveChart";
import styles from "./Home.module.css";

const REFRESH_MS = 60_000;

export default function Home() {
  const [estimate, setEstimate] = useState<Estimate | null>(null);
  const [error, setError] = useState<unknown>(null);
  const latest = useRef(0);

  const load = useCallback(async () => {
    const id = ++latest.current;
    try {
      const data = await getEstimate();
      if (id !== latest.current) return;
      setEstimate(data);
      setError(null);
    } catch (err) {
      if (id !== latest.current) return;
      setError(err);
    }
  }, []);

  useEffect(() => {
    void load();
    // Fetch again every minute, and when the user comes back to the app.
    const timer = window.setInterval(() => void load(), REFRESH_MS);
    const onVisible = () => {
      if (document.visibilityState === "visible") void load();
    };
    const onFocus = () => void load();
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("focus", onFocus);
    return () => {
      latest.current += 1;
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("focus", onFocus);
    };
  }, [load]);

  const asOf = estimate ? new Date(estimate.as_of) : null;

  return (
    <section className={styles.page}>
      <h1 className={styles.srOnly}>Home</h1>
      <ErrorMessage error={error} />
      {!estimate && !error && <p role="status">Loading...</p>}
      {estimate && asOf && (
        <>
          <div className={styles.hero}>
            <p className={styles.heroLabel}>Caffeine in your system now</p>
            <p className={styles.heroValue} data-testid="current-mg">
              {formatMg(estimate.current_mg)}
            </p>
          </div>

          <Link to="/log" className={styles.logButton}>
            Log a drink
          </Link>

          {estimate.today.limit_reached && (
            <p className={styles.warning} role="alert">
              Daily limit reached: you've had {formatMg(estimate.today.total_mg)} today, and the limit is{" "}
              {formatMg(estimate.today.limit_mg)}. Consider stopping for today.
            </p>
          )}

          <dl className={styles.facts}>
            <div className={styles.fact}>
              <dt>Safe to sleep</dt>
              <dd>
                {estimate.safe_to_sleep.is_safe_now || !estimate.safe_to_sleep.at
                  ? "Now"
                  : formatTimeWithDay(estimate.safe_to_sleep.at, asOf)}
              </dd>
            </div>
            <div className={styles.fact}>
              <dt>Today's total</dt>
              <dd>
                {formatMg(estimate.today.total_mg)} of {formatMg(estimate.today.limit_mg)}
              </dd>
            </div>
          </dl>

          <div className={styles.chartBox}>
            <h2 className={styles.chartTitle}>Today's caffeine</h2>
            <CurveChart estimate={estimate} />
            <p className={styles.bedText}>
              Estimated at bedtime ({formatTimeWithDay(estimate.bedtime.at, asOf)}):{" "}
              <strong>{formatMg(estimate.bedtime.estimated_mg)}</strong>
            </p>
          </div>

          <p className={styles.updated}>Updated {formatTime(asOf)}</p>
        </>
      )}
      <Link to="/week" className={styles.weekLink}>
        See the last 7 days
      </Link>
      <Disclaimer />
    </section>
  );
}
