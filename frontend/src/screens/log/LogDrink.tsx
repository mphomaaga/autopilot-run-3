import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError } from "../../api/client";
import { createEntry, listDrinks } from "../../api/endpoints";
import type { Drink, NewEntry } from "../../api/types";
import Disclaimer from "../../components/Disclaimer";
import ErrorMessage from "../../components/ErrorMessage";
import { formatTime, localDate, toDateTime } from "../../lib/time";
import styles from "./Log.module.css";
import SizePicker, { parseSize } from "./SizePicker";

const CLOCK_TIME = /^([01][0-9]|2[0-3]):[0-5][0-9]$/;

export default function LogDrink() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const wanted = Number(params.get("drink"));

  const [drinks, setDrinks] = useState<Drink[] | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [sizeText, setSizeText] = useState("");
  // null means "now": consumed_at is left out of the request.
  const [time, setTime] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      setDrinks(await listDrinks());
    } catch (err) {
      setLoadError(err);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function select(drink: Drink) {
    setSelectedId(drink.id);
    setSizeText(String(drink.preset_sizes_ml[0]));
    setTime(null);
    setError(null);
  }

  // /log?drink=<id> opens with that drink picked.
  useEffect(() => {
    if (!drinks || selectedId !== null || !Number.isInteger(wanted)) return;
    const drink = drinks.find((d) => d.id === wanted);
    if (drink) select(drink);
  }, [drinks, wanted, selectedId]);

  const selected = drinks?.find((d) => d.id === selectedId) ?? null;
  const mine = drinks?.filter((d) => d.is_custom) ?? [];
  const catalogue = drinks?.filter((d) => !d.is_custom) ?? [];

  async function save() {
    if (!selected) return;
    const size = parseSize(sizeText);
    if (size === null) {
      setError("Enter a size as a whole number of ml from 1 to 2000.");
      return;
    }
    const body: NewEntry = { drink_id: selected.id, size_ml: size };
    if (time !== null) {
      if (!CLOCK_TIME.test(time)) {
        setError("Choose a time.");
        return;
      }
      body.consumed_at = toDateTime(localDate(new Date()), time);
    }
    setBusy(true);
    setError(null);
    try {
      await createEntry(body);
      navigate("/history");
    } catch (err) {
      setError(err);
      if (err instanceof ApiError && err.code === "drink_not_found") {
        setSelectedId(null);
        void load();
      }
      setBusy(false);
    }
  }

  function renderDrink(drink: Drink) {
    const on = drink.id === selectedId;
    return (
      <li key={drink.id}>
        <button
          type="button"
          className={on ? `${styles.drinkButton} ${styles.drinkButtonOn}` : styles.drinkButton}
          aria-pressed={on}
          onClick={() => {
            select(drink);
            // The size, time and Save are above the list: bring them into view.
            window.scrollTo({ top: 0 });
          }}
        >
          <span>{drink.name}</span>
          {drink.is_custom && <span className={styles.badge}>Your drink</span>}
        </button>
      </li>
    );
  }

  return (
    <section className={styles.page}>
      <h1>Log a drink</h1>

      {selected && (
        <div className={styles.panel}>
          <h2 className={styles.panelTitle}>{selected.name}</h2>
          <SizePicker drink={selected} value={sizeText} onChange={setSizeText} />

          <p className={styles.label}>Time</p>
          {time === null ? (
            <div className={styles.row}>
              <span>Now</span>
              <button type="button" className="secondary" onClick={() => setTime(formatTime(new Date()))}>
                Change time
              </button>
            </div>
          ) : (
            <div>
              <label htmlFor="log-time">Earlier today</label>
              <input
                id="log-time"
                type="time"
                value={time}
                max={formatTime(new Date())}
                onChange={(e) => setTime(e.target.value)}
              />
              <div className={styles.actions}>
                <button type="button" className="secondary" onClick={() => setTime(null)}>
                  Use now
                </button>
              </div>
            </div>
          )}

          <ErrorMessage error={error} />
          <div className={styles.actions}>
            <button type="button" onClick={save} disabled={busy}>
              Save
            </button>
          </div>
        </div>
      )}

      {!selected && <ErrorMessage error={error} />}
      <ErrorMessage error={loadError} />
      {loadError !== null && (
        <button type="button" className="secondary" onClick={() => void load()}>
          Try again
        </button>
      )}
      {drinks === null && loadError === null && <p role="status">Loading drinks...</p>}

      {drinks !== null && (
        <>
          <h2 className={styles.heading}>Your drinks</h2>
          {mine.length > 0 ? (
            <ul className={styles.list}>{mine.map(renderDrink)}</ul>
          ) : (
            <p className={styles.empty}>You haven't added any drinks of your own yet.</p>
          )}
          <p>
            <Link to="/drinks/new" className={styles.linkButton}>
              Add your own drink
            </Link>
          </p>

          <h2 className={styles.heading}>All drinks</h2>
          <ul className={styles.list}>{catalogue.map(renderDrink)}</ul>
        </>
      )}

      <Disclaimer />
    </section>
  );
}
