import { useId } from "react";
import type { Drink } from "../../api/types";
import { formatMg } from "../../lib/format";
import styles from "./Log.module.css";

/** The size as a whole number from 1 to 2000, or null while the text isn't one. */
export function parseSize(text: string): number | null {
  if (!/^\d+$/.test(text.trim())) return null;
  const size = Number(text.trim());
  return size >= 1 && size <= 2000 ? size : null;
}

/** Caffeine for a drink at a size, unrounded, or null while the size isn't valid. */
export function caffeineFor(drink: Drink, sizeText: string): number | null {
  const size = parseSize(sizeText);
  return size === null ? null : (drink.caffeine_mg_per_100ml * size) / 100;
}

interface Props {
  drink: Drink;
  /** The size as typed. Kept as text so the user can clear the box while typing. */
  value: string;
  onChange: (value: string) => void;
}

/** Preset size buttons, a box to type another size, and the caffeine for that size. */
export default function SizePicker({ drink, value, onChange }: Props) {
  const inputId = useId();
  const mg = caffeineFor(drink, value);
  const size = parseSize(value);
  return (
    <div>
      <p className={styles.label} id={`${inputId}-presets`}>
        Size
      </p>
      <div className={styles.row} role="group" aria-labelledby={`${inputId}-presets`}>
        {drink.preset_sizes_ml.map((preset) => (
          <button
            key={preset}
            type="button"
            className={size === preset ? styles.chipOn : styles.chip}
            aria-pressed={size === preset}
            onClick={() => onChange(String(preset))}
          >
            {preset} ml
          </button>
        ))}
      </div>
      <label htmlFor={inputId}>Or type a size in ml</label>
      <input
        id={inputId}
        type="number"
        inputMode="numeric"
        min={1}
        max={2000}
        step={1}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {mg === null ? (
        <p className={styles.mg}>Enter a whole number of ml from 1 to 2000.</p>
      ) : (
        <p className={styles.mg} aria-live="polite">
          Caffeine: <strong>{formatMg(mg)}</strong>
        </p>
      )}
    </div>
  );
}
