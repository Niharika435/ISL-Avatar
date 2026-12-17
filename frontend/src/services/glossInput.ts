/** Largest gloss list the backend accepts. */
export const MAX_GLOSSES = 50;

/** Longest sentence the backend accepts. */
export const MAX_TEXT_LENGTH = 300;

/** Splits what the user typed into glosses. Spaces and commas both separate glosses. */
export function parseGlossInput(text: string): string[] {
  return text.split(/[\s,]+/).filter((token) => token.length > 0);
}