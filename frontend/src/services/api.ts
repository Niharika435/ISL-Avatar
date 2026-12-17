import type { TranscriptionResult } from "../types/speech";
import type { SequencePlan } from "../types/sequence";
import type { TranslationResult } from "../types/translation";

/** Thrown for any problem talking to the backend. The message is safe to show to the user. */
export class ApiError extends Error {}

async function postJson(path: string, body: unknown, signal?: AbortSignal): Promise<Response> {
  try {
    return await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    });
  } catch {
    throw new ApiError("Could not reach the sign server. Check that the backend is running, then try again.");
  }
}

/** The backend's own explanation for a rejected request, when it gave one as plain text. */
async function readDetail(response: Response): Promise<string | null> {
  try {
    const data: unknown = await response.json();
    const detail = (data as { detail?: unknown } | null)?.detail;
    return typeof detail === "string" ? detail : null;
  } catch {
    return null;
  }
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    throw new ApiError("The sign server sent a reply that could not be read.");
  }
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

/** Turns an English sentence into glosses, plus a report of what was changed (PRD FR-011 to FR-014). */
export async function fetchGloss(text: string, signal?: AbortSignal): Promise<TranslationResult> {
  const response = await postJson("/api/gloss", { text }, signal);

  if (response.status === 422) {
    throw new ApiError((await readDetail(response)) ?? "The text was not accepted. Use 1 to 300 characters.");
  }
  if (!response.ok) {
    throw new ApiError(`The sign server returned an error (HTTP ${response.status}). Try again.`);
  }

  const data = await readJson(response);
  if (!isObject(data) || !Array.isArray(data.glosses) || !Array.isArray(data.items)) {
    throw new ApiError("The sign server sent a reply in an unexpected format.");
  }
  return data as unknown as TranslationResult;
}

/** Asks the backend to turn a gloss list into a timed playlist (PRD FR-016, FR-017, FR-021). */
export async function fetchSequence(glosses: string[], signal?: AbortSignal): Promise<SequencePlan> {
  const response = await postJson("/api/sequence", { glosses }, signal);

  if (response.status === 422) {
    throw new ApiError("The gloss list was not accepted. Use 1 to 50 glosses, each up to 64 characters.");
  }
  if (!response.ok) {
    throw new ApiError(`The sign server returned an error (HTTP ${response.status}). Try again.`);
  }

  const data = await readJson(response);
  if (!isObject(data) || !Array.isArray(data.items)) {
    throw new ApiError("The sign server sent a reply in an unexpected format.");
  }
  return data as unknown as SequencePlan;
}

/** Uploads recorded audio and returns the recognized English text. */
export async function transcribeAudio(
  audio: Blob,
  signal?: AbortSignal,
): Promise<TranscriptionResult> {
  let response: Response;

  try {
    response = await fetch("/api/transcribe", {
      method: "POST",
      headers: {
        "Content-Type": audio.type || "application/octet-stream",
      },
      body: audio,
      signal,
    });
  } catch {
    throw new ApiError(
      "Could not reach the sign server. Check that the backend is running, then try again.",
    );
  }

  if (response.status === 413) {
    throw new ApiError("The audio recording is too large. Please record a shorter clip.");
  }

  if ([415, 422, 503].includes(response.status)) {
    throw new ApiError(
      (await readDetail(response)) ?? "The audio could not be transcribed. Please try again.",
    );
  }

  if (!response.ok) {
    throw new ApiError(
      `The sign server returned an error (HTTP ${response.status}). Try again.`,
    );
  }

  const data = await readJson(response);

  if (
    !isObject(data) ||
    typeof data.text !== "string" ||
    typeof data.language !== "string" ||
    typeof data.confidence !== "number" ||
    typeof data.low_confidence !== "boolean"
  ) {
    throw new ApiError("The sign server sent a reply in an unexpected format.");
  }

  return data as unknown as TranscriptionResult;
}
