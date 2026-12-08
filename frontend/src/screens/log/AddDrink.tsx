import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { createDrink } from "../../api/endpoints";
import Disclaimer from "../../components/Disclaimer";
import ErrorMessage from "../../components/ErrorMessage";
import styles from "./Log.module.css";

function wholeNumber(text: string, min: number, max: number): number | null {
  if (!/^\d+$/.test(text.trim())) return null;
  const n = Number(text.trim());
  return n >= min && n <= max ? n : null;
}

export default function AddDrink() {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [servingMl, setServingMl] = useState("");
  const [caffeineMg, setCaffeineMg] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed.length < 1 || trimmed.length > 60) {
      setError("The name must be 1 to 60 characters.");
      return;
    }
    const serving = wholeNumber(servingMl, 1, 2000);
    if (serving === null) {
      setError("The serving size must be a whole number of ml from 1 to 2000.");
      return;
    }
    const caffeine = wholeNumber(caffeineMg, 1, 1000);
    if (caffeine === null) {
      setError("The caffeine must be a whole number of mg from 1 to 1000.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const drink = await createDrink({ name: trimmed, serving_ml: serving, caffeine_mg: caffeine });
      navigate(`/log?drink=${drink.id}`);
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  return (
    <section className={styles.page}>
      <h1>Add a custom drink</h1>
      <form onSubmit={save} noValidate>
        <label htmlFor="drink-name">Name</label>
        <input
          id="drink-name"
          type="text"
          maxLength={60}
          autoComplete="off"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <p className="hint">1 to 60 characters.</p>

        <label htmlFor="drink-serving">Serving size (ml)</label>
        <input
          id="drink-serving"
          type="number"
          inputMode="numeric"
          min={1}
          max={2000}
          step={1}
          value={servingMl}
          onChange={(e) => setServingMl(e.target.value)}
        />
        <p className="hint">A whole number from 1 to 2000.</p>

        <label htmlFor="drink-caffeine">Caffeine in that serving (mg)</label>
        <input
          id="drink-caffeine"
          type="number"
          inputMode="numeric"
          min={1}
          max={1000}
          step={1}
          value={caffeineMg}
          onChange={(e) => setCaffeineMg(e.target.value)}
        />
        <p className="hint">A whole number from 1 to 1000.</p>

        <ErrorMessage error={error} />
        <div className={styles.actions}>
          <button type="submit" disabled={busy}>
            Save drink
          </button>
          <Link to="/log" className={styles.linkButton}>
            Cancel
          </Link>
        </div>
      </form>
      <Disclaimer />
    </section>
  );
}
