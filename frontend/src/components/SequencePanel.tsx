
import { useEffect, useState, type ChangeEvent } from "react";
import { DEMO_GLOSSES, DEMO_TEXT, SPEED_OPTIONS } from "../config";
import {
  ApiError,
  fetchGloss,
  fetchHealth,
  fetchSequence,
  transcribeAudio,
} from "../services/api";
import { useAudioRecorder } from "../hooks/useAudioRecorder";
import {
  MAX_GLOSSES,
  MAX_TEXT_LENGTH,
  parseGlossInput,
} from "../services/glossInput";
import type { PlaybackSnapshot } from "../three/sequencePlayer";
import type { Viewport } from "../three/Viewport";
import type { PlanItem, SequencePlan } from "../types/sequence";
import type { TranslationResult } from "../types/translation";
import MappingReport from "./MappingReport";

interface SequencePanelProps {
  viewport: Viewport | null;
}

type InputMode = "text" | "gloss";

const REASON_TEXT = {
  no_sign: "no sign in the library",
  no_animation: "sign has no animation",
} as const;

const MAX_AUDIO_BYTES = 10 * 1024 * 1024;

const AUDIO_TYPES: Record<string, string> = {
  wav: "audio/wav",
  mp3: "audio/mpeg",
  webm: "audio/webm",
  ogg: "audio/ogg",
  oga: "audio/ogg",
  m4a: "audio/mp4",
  mp4: "audio/mp4",
  aac: "audio/aac",
  flac: "audio/flac",
};

const ALLOWED_AUDIO_TYPES = new Set([
  "audio/wav",
  "audio/x-wav",
  "audio/mpeg",
  "audio/mp3",
  "audio/webm",
  "audio/ogg",
  "audio/mp4",
  "audio/aac",
  "audio/flac",
]);

function playButtonLabel(
  snapshot: PlaybackSnapshot | null,
): string {
  switch (snapshot?.state) {
    case "playing":
      return "Pause";
    case "paused":
      return "Resume";
    case "finished":
      return "Play again";
    default:
      return "Play";
  }
}

function describeItem(item: PlanItem): string {
  if (item.status === "missing") {
    const reason = item.reason
      ? REASON_TEXT[item.reason]
      : "unsupported";

    return `No validated sign for ${item.gloss} (${reason}). It is skipped.`;
  }

  return item.validated
    ? item.gloss
    : `${item.gloss}: placeholder, not validated`;
}

export default function SequencePanel({
  viewport,
}: SequencePanelProps) {
  const [mode, setMode] = useState<InputMode>("text");
  const [textInput, setTextInput] = useState(DEMO_TEXT);
  const [glossInput, setGlossInput] = useState(DEMO_GLOSSES);

  const [translation, setTranslation] =
    useState<TranslationResult | null>(null);

  const [plan, setPlan] = useState<SequencePlan | null>(null);

  const [snapshot, setSnapshot] =
    useState<PlaybackSnapshot | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const {
    recording,
    audio,
    error: recordingError,
    startRecording,
    stopRecording,
  } = useAudioRecorder();

  const [transcribing, setTranscribing] = useState(false);

  const [transcriptionInfo, setTranscriptionInfo] =
    useState<string | null>(null);

  // Whisper readiness state.
  const [asrReady, setAsrReady] = useState(false);
  const [asrLoading, setAsrLoading] = useState(false);
  const [asrError, setAsrError] = useState<string | null>(null);

  // Uploaded audio state.
  const [uploadedAudio, setUploadedAudio] =
    useState<Blob | null>(null);

  const [uploadedAudioName, setUploadedAudioName] =
    useState("");

  const [audioSelectionError, setAudioSelectionError] =
    useState(false);

  // Subscribe to avatar playback.
  useEffect(() => {
    if (!viewport) return;

    return viewport.subscribePlayback(setSnapshot);
  }, [viewport]);

  // Check Whisper readiness immediately and every five seconds.
  useEffect(() => {
    let active = true;
    let controller: AbortController | null = null;

    async function checkHealth() {
      controller?.abort();

      const currentController = new AbortController();
      controller = currentController;

      try {
        const health = await fetchHealth(
          currentController.signal,
        );

        if (!active) return;

        setAsrReady(health.asr_ready);
        setAsrLoading(health.asr_loading);
        setAsrError(health.asr_error);
      } catch (err) {
        if (!active || currentController.signal.aborted) {
          return;
        }

        setAsrReady(false);
        setAsrLoading(false);

        setAsrError(
          err instanceof Error
            ? err.message
            : "Could not check speech recognition status.",
        );
      }
    }

    void checkHealth();

    const interval = window.setInterval(() => {
      void checkHealth();
    }, 5000);

    return () => {
      active = false;
      window.clearInterval(interval);
      controller?.abort();
    };
  }, []);

  // Start a new microphone recording.
  async function handleStartRecording() {
    setError(null);
    setNotice(null);
    setTranscriptionInfo(null);

    setUploadedAudio(null);
    setUploadedAudioName("");
    setAudioSelectionError(false);

    await startRecording();
  }

  // Validate and select an uploaded audio file.
  function handleAudioUpload(
    event: ChangeEvent<HTMLInputElement>,
  ) {
    const file = event.target.files?.[0];

    if (!file) return;

    setError(null);
    setNotice(null);
    setTranscriptionInfo(null);

    setAudioSelectionError(false);
    setUploadedAudio(null);
    setUploadedAudioName("");

    if (file.size === 0) {
      setAudioSelectionError(true);
      setError("The selected audio file is empty.");
      event.target.value = "";
      return;
    }

    if (file.size > MAX_AUDIO_BYTES) {
      setAudioSelectionError(true);
      setError(
        "Audio file is too large. Maximum size is 10 MB.",
      );
      event.target.value = "";
      return;
    }

    const extension = file.name
      .split(".")
      .pop()
      ?.toLowerCase();

    const reportedType = file.type.toLowerCase();

    const detectedType = ALLOWED_AUDIO_TYPES.has(
      reportedType,
    )
      ? reportedType
      : extension
        ? AUDIO_TYPES[extension] ?? ""
        : "";

    if (!ALLOWED_AUDIO_TYPES.has(detectedType)) {
      setAudioSelectionError(true);

      setError(
        "Unsupported audio format. Choose WAV, MP3, WEBM, OGG, M4A, AAC, or FLAC.",
      );

      event.target.value = "";
      return;
    }

    setUploadedAudio(
      new Blob([file], { type: detectedType }),
    );

    setUploadedAudioName(file.name);
  }

  // Convert recorded or uploaded audio into English text.
  async function handleTranscribe() {
    const selectedAudio = uploadedAudio ?? audio;

    if (!selectedAudio || audioSelectionError) {
      return;
    }

    if (!asrReady) {
      setError(
        asrLoading
          ? "Speech recognition is still loading. Please wait."
          : asrError ??
              "Speech recognition is currently unavailable.",
      );
      return;
    }

    setTranscribing(true);
    setError(null);
    setNotice(null);
    setTranscriptionInfo(null);

    try {
      const result = await transcribeAudio(selectedAudio);

      setTextInput(result.text);
      setTranslation(null);
      setPlan(null);

      if (result.low_confidence) {
        setTranscriptionInfo(
          `Low transcription confidence (${Math.round(
            result.confidence * 100,
          )}%). Please review and edit the text.`,
        );
      } else {
        setTranscriptionInfo(
          `Speech recognized successfully. Language: ${
            result.language
          }. Approximate confidence: ${Math.round(
            result.confidence * 100,
          )}%.`,
        );
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not transcribe the audio. Please try again.",
      );
    } finally {
      setTranscribing(false);
    }
  }

  // Translate text or build a sequence from glosses.
  async function handleBuild() {
    if (!viewport) return;

    setError(null);
    setNotice(null);

    let typedGlosses: string[] = [];
    let text = "";

    if (mode === "text") {
      text = textInput.trim();

      if (text.length === 0) {
        setError(
          `Type a sentence first, for example: ${DEMO_TEXT}`,
        );
        return;
      }

      if (text.length > MAX_TEXT_LENGTH) {
        setError(
          `That sentence is too long (${text.length} characters). The limit is ${MAX_TEXT_LENGTH}.`,
        );
        return;
      }
    } else {
      typedGlosses = parseGlossInput(glossInput);

      if (typedGlosses.length === 0) {
        setError(
          "Type at least one gloss, for example TEST_WAVE.",
        );
        return;
      }

      if (typedGlosses.length > MAX_GLOSSES) {
        setError(
          `Too many glosses (${typedGlosses.length}). The limit is ${MAX_GLOSSES}.`,
        );
        return;
      }
    }

    setBusy(true);

    try {
      let glosses = typedGlosses;

      if (mode === "text") {
        const result = await fetchGloss(text);

        setTranslation(result);

        if (result.glosses.length === 0) {
          setPlan(null);
          setNotice(
            "There was nothing to translate in that text.",
          );
          return;
        }

        glosses = result.glosses;
      } else {
        setTranslation(null);
      }

      const newPlan = await fetchSequence(glosses);

      setPlan(newPlan);

      const loaded = viewport.loadSequence(newPlan.items);

      if (loaded && loaded.skippedClips.length > 0) {
        setNotice(
          `These animations are missing from the avatar file and were skipped: ${loaded.skippedClips.join(", ")}.`,
        );
      }

      if (!loaded || loaded.playableCount === 0) {
        setNotice(
          (previous) =>
            previous ?? "None of these has a playable sign.",
        );
      } else {
        viewport.play();
      }
    } catch (err) {
      setPlan(null);

      setError(
        err instanceof ApiError
          ? err.message
          : "Something went wrong while building the sequence.",
      );
    } finally {
      setBusy(false);
    }
  }

  function handlePlayPause() {
    if (!viewport) return;

    if (snapshot?.state === "playing") {
      viewport.pause();
    } else {
      viewport.play();
    }
  }

  const playable =
    plan !== null &&
    plan.items.some((item) => item.status === "ok");

  const speed = snapshot?.speed ?? 1;
  const total = plan?.items.length ?? 0;

  let statusText = "";

  if (snapshot && plan && playable) {
    const current = plan.items.find(
      (item) => item.position === snapshot.currentPosition,
    );

    if (snapshot.state === "playing" && current) {
      statusText = `Playing sign ${current.position + 1} of ${total}: ${current.gloss}`;
    } else if (snapshot.state === "paused") {
      statusText = "Paused";
    } else if (snapshot.state === "finished") {
      statusText = "Finished";
    }
  }

  const buildLabel =
    mode === "text" ? "Translate and play" : "Build and play";

  const hasSelectedAudio =
    (uploadedAudio !== null || audio !== null) &&
    !audioSelectionError;

  return (
    <section
      aria-label="Sign sequence"
      className="sequence-panel"
    >
      <h2>English to signs (developer test)</h2>

      <p className="notice">
        Every sign here is{" "}
        <strong>an unvalidated placeholder</strong> using
        generic animations of a test robot. These are{" "}
        <strong>not ISL signs</strong>.
      </p>

      <fieldset className="mode-switch">
        <legend>Input</legend>

        <label>
          <input
            type="radio"
            name="mode"
            checked={mode === "text"}
            onChange={() => setMode("text")}
          />
          English text
        </label>

        <label>
          <input
            type="radio"
            name="mode"
            checked={mode === "gloss"}
            onChange={() => setMode("gloss")}
          />
          Glosses (developer)
        </label>
      </fieldset>

      {mode === "text" && (
        <div className="audio-recorder">
          <h3>Speech input</h3>

          <p role="status">
            {asrReady
              ? "Speech recognition is ready."
              : asrLoading
                ? "Speech recognition model is loading. Please wait..."
                : asrError
                  ? `Speech recognition unavailable: ${asrError}`
                  : "Checking speech recognition status..."}
          </p>

          <h4>Record using microphone</h4>

          <button
            type="button"
            onClick={() => void handleStartRecording()}
            disabled={
              recording ||
              transcribing ||
              busy ||
              !asrReady
            }
          >
            {recording ? "Recording..." : "Start recording"}
          </button>

          {recording && (
            <button
              type="button"
              onClick={stopRecording}
            >
              Stop recording
            </button>
          )}

          {recording && (
            <p role="status">
              Recording in progress. Maximum duration: 30
              seconds.
            </p>
          )}

          {recordingError && (
            <p role="alert">{recordingError}</p>
          )}

          <h4>Or upload an audio file</h4>

          <input
            type="file"
            accept=".wav,.mp3,.webm,.ogg,.oga,.m4a,.mp4,.aac,.flac,audio/*"
            disabled={
              recording ||
              transcribing ||
              busy
            }
            onChange={handleAudioUpload}
          />

          {uploadedAudioName && (
            <p>Selected file: {uploadedAudioName}</p>
          )}

          {hasSelectedAudio && (
            <button
              type="button"
              onClick={() => void handleTranscribe()}
              disabled={
                transcribing ||
                busy ||
                !asrReady
              }
            >
              {transcribing
                ? "Transcribing..."
                : "Convert speech to text"}
            </button>
          )}

          {transcriptionInfo && (
            <p role="status">{transcriptionInfo}</p>
          )}
        </div>
      )}

      {mode === "text" ? (
        <>
          <label htmlFor="text-input">
            English sentence
          </label>

          <input
            id="text-input"
            type="text"
            value={textInput}
            maxLength={MAX_TEXT_LENGTH}
            onChange={(event) =>
              setTextInput(event.target.value)
            }
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                void handleBuild();
              }
            }}
            spellCheck={false}
          />
        </>
      ) : (
        <>
          <label htmlFor="gloss-input">
            Glosses (separate with spaces)
          </label>

          <input
            id="gloss-input"
            type="text"
            value={glossInput}
            onChange={(event) =>
              setGlossInput(event.target.value)
            }
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                void handleBuild();
              }
            }}
            spellCheck={false}
          />
        </>
      )}

      <button
        type="button"
        onClick={() => void handleBuild()}
        disabled={!viewport || busy}
      >
        {busy ? "Working…" : buildLabel}
      </button>

      {!viewport && (
        <p>Waiting for the avatar to load…</p>
      )}

      {error && (
        <div role="alert" className="panel-error">
          <p>{error}</p>

          <button
            type="button"
            onClick={() => void handleBuild()}
            disabled={!viewport || busy}
          >
            Try again
          </button>
        </div>
      )}

      {notice && <p role="status">{notice}</p>}

      {mode === "text" && translation && (
        <MappingReport translation={translation} />
      )}

      {plan && (
        <>
          <ol
            className="gloss-list"
            aria-label="Gloss sequence"
          >
            {plan.items.map((item) => {
              const isCurrent =
                snapshot?.currentPosition === item.position &&
                snapshot.state !== "idle";

              return (
                <li
                  key={item.position}
                  aria-current={
                    isCurrent ? "step" : undefined
                  }
                  className={`${isCurrent ? "current" : ""} ${
                    item.status === "missing" ? "missing" : ""
                  }`}
                >
                  <span
                    className="marker"
                    aria-hidden="true"
                  >
                    {isCurrent
                      ? "▶"
                      : item.status === "missing"
                        ? "⚠"
                        : ""}
                  </span>

                  <span>{describeItem(item)}</span>
                </li>
              );
            })}
          </ol>

          {plan.missing_count > 0 && (
            <p>
              {plan.missing_count} sign
              {plan.missing_count === 1
                ? " was"
                : "s were"}{" "}
              not available and skipped. Nothing was
              substituted.
            </p>
          )}

          {playable && (
            <div className="sequence-controls">
              <button
                type="button"
                onClick={handlePlayPause}
              >
                {playButtonLabel(snapshot)}
              </button>

              <button
                type="button"
                onClick={() => viewport?.restart()}
              >
                Restart
              </button>

              <label htmlFor="speed-select">
                Speed
              </label>

              <select
                id="speed-select"
                value={speed}
                onChange={(event) =>
                  viewport?.setSpeed(
                    Number(event.target.value),
                  )
                }
              >
                {SPEED_OPTIONS.map((option) => (
                  <option key={option} value={option}>
                    {option}×
                  </option>
                ))}
              </select>
            </div>
          )}

          <p
            role="status"
            aria-live="polite"
            className="playback-status"
          >
            {statusText}
          </p>
        </>
      )}
    </section>
  );
}
