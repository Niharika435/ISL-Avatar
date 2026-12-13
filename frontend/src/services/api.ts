import type { SequencePlan } from "../types/sequence";

export class ApiError extends Error {}

export async function fetchSequence(
  glosses: string[],
  signal?: AbortSignal,
): Promise<SequencePlan> {
  let response: Response;

  try {
    response = await fetch("/api/sequence", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ glosses }),
      signal,
    });
  } catch {
    throw new ApiError(
      "Could not reach the sign server. Check that the backend is running, then try again.",
    );
  }

  if (response.status === 422) {
    throw new ApiError(
      "The gloss list was not accepted. Use 1 to 50 glosses, each up to 64 characters.",
    );
  }

  if (!response.ok) {
    throw new ApiError(
      `The sign server returned an error (HTTP ${response.status}). Try again.`,
    );
  }

  let data: unknown;

  try {
    data = await response.json();
  } catch {
    throw new ApiError("The sign server sent a reply that could not be read.");
  }

  if (
    typeof data !== "object" ||
    data === null ||
    !Array.isArray((data as { items?: unknown }).items)
  ) {
    throw new ApiError("The sign server sent a reply in an unexpected format.");
  }

  return data as SequencePlan;
}