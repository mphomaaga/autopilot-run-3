import { useEffect, useState } from "react";
import { getWeek } from "../../api/endpoints";
import type { WeekDay } from "../../api/types";
import Disclaimer from "../../components/Disclaimer";
import ErrorMessage from "../../components/ErrorMessage";
import { formatMg } from "../../lib/format";
import styles from "./Home.module.css";

/** "Mon 9 Mar" for a "YYYY-MM-DD" date. Read as a plain calendar date, so no time zone is involved. */
function dayLabel(date: string): string {
  return new Date(`${date}T00:00:00Z`).toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  });
}

export default function Week() {
  const [days, setDays] = useState<WeekDay[] | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let cancelled = false;
    getWeek()
      .then((week) => {
        if (!cancelled) setDays(week.days);
      })
      .catch((err) => {
        if (!cancelled) setError(err);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const max = days ? Math.max(1, ...days.map((d) => d.total_mg)) : 1;

  return (
    <section>
      <h1>Last 7 days</h1>
      <ErrorMessage error={error} />
      {!days && !error && <p role="status">Loading...</p>}
      {days && (
        <ul className={styles.bars} aria-label="Caffeine per day">
          {days.map((day, i) => (
            <li key={day.date} className={styles.bar}>
              <span className={styles.barDay}>{i === days.length - 1 ? "Today" : dayLabel(day.date)}</span>
              <span className={styles.barTrack} aria-hidden="true">
                <span className={styles.barFill} style={{ width: `${(day.total_mg / max) * 100}%` }} />
              </span>
              <span className={styles.barValue}>{formatMg(day.total_mg)}</span>
            </li>
          ))}
        </ul>
      )}
      <Disclaimer />
    </section>
  );
}
