import { useState } from "react";
import { ApiError } from "../../api/client";
import { deleteEntry, rateEntry, updateEntry } from "../../api/endpoints";
import type { Drink, Entry } from "../../api/types";
import ErrorMessage from "../../components/ErrorMessage";
import { formatMg } from "../../lib/format";
import { formatTime, localDate, toDateTime } from "../../lib/time";
import styles from "./Log.module.css";
import SizePicker, { parseSize } from "./SizePicker";

interface Props {
  entry: Entry;
  /** Loads the drinks the user can pick when editing. The parent keeps the result. */
  loadDrinks: () => Promise<Drink[]>;
  /** Called after a successful edit, delete or rating: the parent fetches the list again. */
  onChanged: () => void;
  /** Called with an error to show above the list. The parent also fetches the list again. */
  onFail: (err: unknown) => void;
}

type Mode = "view" | "edit" | "confirm";

/** Errors that mean the entry is gone or locked: the form can't help, so the list is refreshed. */
function isStale(err: unknown): boolean {
  return err instanceof ApiError && (err.code === "entry_locked" || err.code === "entry_not_found");
}

export default function EntryRow({ entry, loadDrinks, onChanged, onFail }: Props) {
  const [mode, setMode] = useState<Mode>("view");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [drinks, setDrinks] = useState<Drink[]>([]);
  const [drinkId, setDrinkId] = useState(entry.drink_id);
  const [sizeText, setSizeText] = useState(String(entry.size_ml));
  const [timeText, setTimeText] = useState(formatTime(entry.consumed_at));

  const originalTime = formatTime(entry.consumed_at);

  async function startEdit() {
    setBusy(true);
    setError(null);
    try {
      setDrinks(await loadDrinks());
      setDrinkId(entry.drink_id);
      setSizeText(String(entry.size_ml));
      setTimeText(originalTime);
      setMode("edit");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  function cancel() {
    setMode("view");
    setError(null);
  }

  function pickDrink(id: number) {
    setDrinkId(id);
    const drink = drinks.find((d) => d.id === id);
    if (drink) setSizeText(String(drink.preset_sizes_ml[0]));
  }

  async function saveEdit() {
    const size = parseSize(sizeText);
    if (size === null) {
      setError("Enter a size as a whole number of ml from 1 to 2000.");
      return;
    }
    if (!/^([01][0-9]|2[0-3]):[0-5][0-9]$/.test(timeText)) {
      setError("Choose a time.");
      return;
    }
    // An unchanged time sends the original consumed_at back. A changed one stays on the entry's own day.
    const consumedAt =
      timeText === originalTime ? entry.consumed_at : toDateTime(localDate(entry.consumed_at), timeText);
    setBusy(true);
    setError(null);
    try {
      await updateEntry(entry.id, { drink_id: drinkId, size_ml: size, consumed_at: consumedAt });
      setMode("view");
      onChanged();
    } catch (err) {
      if (isStale(err)) {
        setMode("view");
        onFail(err);
      } else {
        setError(err);
      }
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    setBusy(true);
    try {
      await deleteEntry(entry.id);
      onChanged();
    } catch (err) {
      setMode("view");
      onFail(err);
    } finally {
      setBusy(false);
    }
  }

  async function rate(stars: number) {
    setBusy(true);
    try {
      await rateEntry(entry.id, stars);
      onChanged();
    } catch (err) {
      onFail(err);
    } finally {
      setBusy(false);
    }
  }

  if (mode === "edit") {
    const drink = drinks.find((d) => d.id === drinkId);
    const selectId = `entry-${entry.id}-drink`;
    const timeId = `entry-${entry.id}-time`;
    return (
      <li className={styles.entry}>
        <form
          className={styles.form}
          onSubmit={(e) => {
            e.preventDefault();
            void saveEdit();
          }}
          noValidate
        >
          <label htmlFor={selectId}>Drink</label>
          <select id={selectId} value={drinkId} onChange={(e) => pickDrink(Number(e.target.value))}>
            {drinks.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
                {d.is_custom ? " (yours)" : ""}
              </option>
            ))}
          </select>
          {drink && <SizePicker drink={drink} value={sizeText} onChange={setSizeText} />}
          <label htmlFor={timeId}>Time</label>
          <input id={timeId} type="time" value={timeText} onChange={(e) => setTimeText(e.target.value)} />
          <p className="hint">The drink stays on the same day.</p>
          <ErrorMessage error={error} />
          <div className={styles.actions}>
            <button type="submit" disabled={busy}>
              Save changes
            </button>
            <button type="button" className="secondary" onClick={cancel} disabled={busy}>
              Cancel
            </button>
          </div>
        </form>
      </li>
    );
  }

  return (
    <li className={styles.entry}>
      <div className={styles.entryTop}>
        <div>
          <span className={styles.entryName}>{entry.drink_name}</span>
          <p className={styles.entryMeta}>
            {entry.size_ml} ml at {formatTime(entry.consumed_at)}
          </p>
        </div>
        <strong>{formatMg(entry.caffeine_mg)}</strong>
      </div>

      <div className={styles.stars} role="group" aria-label={`Rating for ${entry.drink_name}`}>
        {[1, 2, 3, 4, 5].map((n) => {
          const on = entry.stars !== null && n <= entry.stars;
          return (
            <button
              key={n}
              type="button"
              className={on ? `${styles.star} ${styles.starOn}` : styles.star}
              aria-label={`${n} ${n === 1 ? "star" : "stars"}`}
              aria-pressed={entry.stars === n}
              disabled={busy}
              onClick={() => void rate(n)}
            >
              {on ? "★" : "☆"}
            </button>
          );
        })}
      </div>

      <ErrorMessage error={error} />

      {mode === "confirm" ? (
        <div className={styles.confirm} role="alertdialog" aria-label="Confirm delete">
          <p>Delete this drink and its rating?</p>
          <div className={styles.actions}>
            <button type="button" className={styles.danger} onClick={() => void remove()} disabled={busy}>
              Yes, delete
            </button>
            <button type="button" className="secondary" onClick={cancel} disabled={busy}>
              Keep it
            </button>
          </div>
        </div>
      ) : (
        <div className={styles.actions}>
          <button type="button" className="secondary" onClick={() => void startEdit()} disabled={busy}>
            Edit
          </button>
          <button type="button" className="secondary" onClick={() => setMode("confirm")} disabled={busy}>
            Delete
          </button>
        </div>
      )}
    </li>
  );
}
