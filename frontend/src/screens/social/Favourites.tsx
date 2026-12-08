import { useEffect, useState } from "react";
import { getFavourites } from "../../api/endpoints";
import type { Favourites as FavouritesData } from "../../api/types";
import ErrorMessage from "../../components/ErrorMessage";
import { formatStars } from "../../lib/format";
import styles from "./Social.module.css";

export default function Favourites() {
  const [data, setData] = useState<FavouritesData | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    let cancelled = false;
    getFavourites()
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((err) => {
        if (!cancelled) setError(err);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section>
      <h1>Favourites</h1>
      <ErrorMessage error={error} />
      {!data && !error && <p role="status">Loading...</p>}
      {data && (
        <>
          <h2 className={styles.heading}>Your top 5</h2>
          {data.top.length === 0 ? (
            <p className={styles.empty}>
              Nothing here yet. A drink needs at least 3 ratings to appear in your top 5.
            </p>
          ) : (
            <ol className={styles.list}>
              {data.top.slice(0, 5).map((drink, i) => (
                <li key={`${drink.drink_name}-${i}`} className={styles.row}>
                  <span className={styles.rowName}>
                    {i + 1}. {drink.drink_name}
                  </span>
                  <span className={styles.stars} aria-label={`${formatStars(drink.average_stars)} stars on average`}>
                    {formatStars(drink.average_stars)} ★
                  </span>
                </li>
              ))}
            </ol>
          )}

          <h2 className={styles.heading}>Most logged</h2>
          <div className={styles.stat}>
            {data.most_logged ? (
              <>
                <p className={styles.statValue}>{data.most_logged.drink_name}</p>
                <p className={styles.statTitle}>
                  Logged {data.most_logged.count} {data.most_logged.count === 1 ? "time" : "times"}
                </p>
              </>
            ) : (
              <p className={styles.statTitle}>No drinks logged yet.</p>
            )}
          </div>
          <p className="hint">Both cover the last 90 days.</p>
        </>
      )}
    </section>
  );
}
