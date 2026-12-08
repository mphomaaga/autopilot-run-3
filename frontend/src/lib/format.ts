/** Caffeine in whole mg, for example "80 mg". The API sends unrounded numbers; only display rounds. */
export function formatMg(mg: number): string {
  return `${Math.round(mg)} mg`;
}

/** An average star rating with 1 decimal, for example "4.7". */
export function formatStars(stars: number): string {
  return stars.toFixed(1);
}
