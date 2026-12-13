/** Largest gloss list the backend accepts. */
export const MAX_GLOSSES = 50;

/** Splits text into glosses using spaces or commas. */
export function parseGlossInput(text: string): string[] {
  return text.split(/[\s,]+/).filter((token) => token.length > 0);
}
