import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { listDrinks, listEntries } from "../../api/endpoints";
import type { EntriesResponse, LogDay } from "../../api/types";
import Disclaimer from "../../components/Disclaimer";
import ErrorMessage from "../../components/ErrorMessage";
import { formatMg } from "../../lib/format";
import EntryRow from "./EntryRow";
import styles from "./Log.module.css";

export default function History() {
  const [data, setData] = useState<EntriesResponse | null>(null);
  const [error, setError] = useState<unknown>(null);

  /** Fetches both days again. Keeps the old list on screen until the new one arrives. */
  const reload = useCallback(async () => {
    try {
      setData(await listEntries());
    } catch (err) {
      setError(err);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  // Fetched each time an edit starts, so a drink added since then shows up.
  const loadDrinks = useCallback(() => listDrinks(), []);

  const changed = useCallback(() => {
    setError(null);
    void reload();
  }, [reload]);

  const failed = useCallback(
    (err: unknown) => {
      setError(err);
      // The entry may be gone or locked (midnight passed): show what the server now says.
      if (err instanceof ApiError && (err.code === "entry_locked" || err.code === "entry_not_found")) {
        void reload();
      }
    },
    [reload],
  );

  function renderDay(title: string, day: LogDay) {
    return (
      <div className={styles.day}>
        <div className={styles.dayHeader}>
          <h2>{title}</h2>
          <span>
            Total: <strong>{formatMg(day.total_mg)}</strong>
          </span>
        </div>
        {day.entries.length === 0 ? (
          <p className={styles.empty}>No drinks logged.</p>
        ) : (
          <ul className={styles.list}>
            {day.entries.map((entry) => (
              <EntryRow key={entry.id} entry={entry} loadDrinks={loadDrinks} onChanged={changed} onFail={failed} />
            ))}
          </ul>
        )}
      </div>
    );
  }

  return (
    <section className={styles.page}>
      <h1>My log</h1>
      <ErrorMessage error={error} />
      {data === null && error === null && <p role="status">Loading...</p>}
      {data === null && error !== null && (
        <button type="button" className="secondary" onClick={() => void reload()}>
          Try again
        </button>
      )}
      {data !== null && (
        <>
          {renderDay("Today", data.today)}
          {renderDay("Yesterday", data.yesterday)}
        </>
      )}
      <Disclaimer />
    </section>
  );
}
