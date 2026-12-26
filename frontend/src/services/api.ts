
import type { TranscriptionResult } from "../types/speech";
import type { SequencePlan } from "../types/sequence";
import type { TranslationResult } from "../types/translation";
import type { SignLandmarks } from "../types/landmarks";
export class ApiError extends Error {}

export interface ApiHealth {
  status: string;
  sign_count: number;
  asr_ready: boolean;
  asr_loading: boolean;
  asr_error: string | null;
}

async function postJson(
  path: string,
  body: unknown,
  signal?: AbortSignal,
): Promise<Response> {
  try {
    return await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    });
  } catch {
    throw new ApiError(
      "Could not reach the sign server. Check that the backend is running, then try again.",
    );
  }
}

async function readDetail(
  response: Response,
): Promise<string | null> {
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
    throw new ApiError(
      "The sign server sent a reply that could not be read.",
    );
  }
}

function isObject(
  value: unknown,
): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

/** Checks backend and Whisper readiness. */
export async function fetchHealth(
  signal?: AbortSignal,
): Promise<ApiHealth> {
  let response: Response;

  try {
    response = await fetch("/api/health", {
      method: "GET",
      signal,
    });
  } catch {
    throw new ApiError(
      "Could not reach the sign server. Check that the backend is running.",
    );
  }

  if (!response.ok) {
    throw new ApiError(
      `Health check failed (HTTP ${response.status}).`,
    );
  }

  const data = await readJson(response);

  if (
    !isObject(data) ||
    typeof data.status !== "string" ||
    typeof data.sign_count !== "number" ||
    typeof data.asr_ready !== "boolean" ||
    typeof data.asr_loading !== "boolean" ||
    !(
      typeof data.asr_error === "string" ||
      data.asr_error === null
    )
  ) {
    throw new ApiError(
      "The sign server returned an unexpected health response.",
    );
  }

  return data as unknown as ApiHealth;
}

/** Converts an English sentence into glosses and a mapping report. */
export async function fetchGloss(
  text: string,
  signal?: AbortSignal,
): Promise<TranslationResult> {
  const response = await postJson(
    "/api/gloss",
    { text },
    signal,
  );

  if (response.status === 422) {
    throw new ApiError(
      (await readDetail(response)) ??
        "The text was not accepted. Use 1 to 300 characters.",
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
    !Array.isArray(data.glosses) ||
    !Array.isArray(data.items)
  ) {
    throw new ApiError(
      "The sign server sent a reply in an unexpected format.",
    );
  }

  return data as unknown as TranslationResult;
}

/** Turns a gloss list into a timed playlist. */
export async function fetchSequence(
  glosses: string[],
  signal?: AbortSignal,
): Promise<SequencePlan> {
  const response = await postJson(
    "/api/sequence",
    { glosses },
    signal,
  );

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

  const data = await readJson(response);

  if (!isObject(data) || !Array.isArray(data.items)) {
    throw new ApiError(
      "The sign server sent a reply in an unexpected format.",
    );
  }

  return data as unknown as SequencePlan;
}

/** Uploads recorded or selected audio and returns recognized English text. */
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
    throw new ApiError(
      "The audio recording is too large. Please choose or record a smaller file.",
    );
  }

  if (response.status === 429) {
    const retryAfter = response.headers.get("Retry-After");
    throw new ApiError(
      retryAfter
        ? `You have reached the transcription limit. Please wait ${retryAfter} seconds before trying again.`
        : "You have reached the transcription limit. Please try again later.",
    );
  }

  if ([415, 422, 503].includes(response.status)) {
    throw new ApiError(
      (await readDetail(response)) ??
        "The audio could not be transcribed. Please try again.",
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
    throw new ApiError(
      "The sign server sent a reply in an unexpected format.",
    );
  }

  return data as unknown as TranscriptionResult;
}
export async function fetchLandmarks(
  signName: string,
  signal?: AbortSignal,
): Promise<SignLandmarks> {
  let response: Response;

  try {
    response = await fetch(
      `/api/landmarks/${encodeURIComponent(signName)}`,
      { method: "GET", signal },
    );
  } catch {
    throw new ApiError(
      "Could not reach the sign server. Check that the backend is running.",
    );
  }

  if (response.status === 404) {
    throw new ApiError(`No landmark data found for ${signName}.`);
  }

  if (!response.ok) {
    throw new ApiError(
      `Landmark request failed (HTTP ${response.status}).`,
    );
  }

  const data = await readJson(response);

  if (
    !isObject(data) ||
    data.source !== "mmpose" ||
    typeof data.sign !== "string" ||
    typeof data.frames !== "number" ||
    !Array.isArray(data.body) ||
    !Array.isArray(data.left_hand) ||
    !Array.isArray(data.right_hand)
  ) {
    throw new ApiError("The sign server returned invalid landmark data.");
  }

  return data as unknown as SignLandmarks;
}

/** Names of every sign that has landmark data. */
export async function fetchLandmarkCatalog(
  signal?: AbortSignal,
): Promise<string[]> {
  let response: Response;

  try {
    response = await fetch("/api/landmarks", { method: "GET", signal });
  } catch {
    throw new ApiError(
      "Could not reach the sign server. Check that the backend is running.",
    );
  }

  if (!response.ok) {
    throw new ApiError(
      `Could not list the dataset signs (HTTP ${response.status}). Restart the backend if it was just updated.`,
    );
  }

  const data = await readJson(response);

  if (
    !isObject(data) ||
    !Array.isArray(data.signs) ||
    !data.signs.every((name) => typeof name === "string")
  ) {
    throw new ApiError("The sign server returned an invalid sign list.");
  }

  return data.signs as string[];
}
