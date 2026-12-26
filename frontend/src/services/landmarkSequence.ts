import type { SignLandmarks } from "../types/landmarks";

export interface SignMatch {
  position: number;
  /** The gloss or glosses this entry came from. */
  label: string;
  /** Exact ISL500 sign name, or null when there is no data. */
  sign: string | null;
}

export type ResolvedSign = SignMatch &
  (
    | { status: "ready"; data: SignLandmarks }
    | { status: "unavailable" }
    | { status: "failed"; message: string }
  );

const MAX_JOINED_GLOSSES = 3;

function key(text: string): string {
  return text.toLowerCase().replace(/[^a-z0-9]/g, "");
}

/**
 * Matches glosses to dataset sign names, ignoring case and punctuation.
 * Neighbours are joined when the dataset names a phrase as one word
 * (GOOD MORNING -> Goodmorning). No synonyms or near matches are tried.
 */
export function matchSigns(glosses: string[], catalog: string[]): SignMatch[] {
  const signs = new Map(catalog.map((name) => [key(name), name]));
  const matches: SignMatch[] = [];

  for (let i = 0; i < glosses.length; ) {
    let length = Math.min(MAX_JOINED_GLOSSES, glosses.length - i);
    let sign: string | undefined;

    for (; length > 0; length -= 1) {
      sign = signs.get(key(glosses.slice(i, i + length).join("")));
      if (sign) break;
    }

    length = Math.max(length, 1);
    matches.push({
      position: matches.length,
      label: glosses.slice(i, i + length).join(" "),
      sign: sign ?? null,
    });
    i += length;
  }

  return matches;
}

/** Downloads each matched sign once. A failed request affects only that sign. */
export async function resolveSigns(
  matches: SignMatch[],
  fetchSign: (name: string, signal?: AbortSignal) => Promise<SignLandmarks>,
  signal?: AbortSignal,
): Promise<ResolvedSign[]> {
  const requests = new Map<string, Promise<SignLandmarks>>();

  const resolved = await Promise.all(
    matches.map(async (match): Promise<ResolvedSign> => {
      if (!match.sign) return { ...match, status: "unavailable" };

      let request = requests.get(match.sign);
      if (!request) {
        request = fetchSign(match.sign, signal);
        requests.set(match.sign, request);
      }

      try {
        const data = await request;
        if (data.body.length === 0) {
          return { ...match, status: "failed", message: "The clip has no frames." };
        }
        return { ...match, status: "ready", data };
      } catch (err) {
        return {
          ...match,
          status: "failed",
          message: err instanceof Error ? err.message : "Request failed.",
        };
      }
    }),
  );

  signal?.throwIfAborted();
  return resolved;
}
