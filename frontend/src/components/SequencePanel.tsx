
import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { DEMO_GLOSSES, DEMO_TEXT, SPEED_OPTIONS } from "../config";
import {
  ApiError,
  fetchGloss,
  fetchHealth,
  fetchLandmarkCatalog,
  fetchLandmarks,
  transcribeAudio,
} from "../services/api";
import { useAudioRecorder } from "../hooks/useAudioRecorder";
import {
  MAX_GLOSSES,
  MAX_TEXT_LENGTH,
  parseGlossInput,
} from "../services/glossInput";
import {
  matchSigns,
  resolveSigns,
  type ResolvedSign,
} from "../services/landmarkSequence";
import type { PlaybackSnapshot } from "../three/sequencePlayer";
import type { Viewport } from "../three/Viewport";
import type { ArmMode } from "../three/retargeting/avatarRetargeter";
import type { TranslationResult } from "../types/translation";
import MappingReport from "./MappingReport";

interface SequencePanelProps {
  viewport: Viewport | null;
}

type InputMode = "text" | "gloss";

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

function describeSign(
  item: ResolvedSign,
  snapshot: PlaybackSnapshot | null,
): string {
  if (item.status === "unavailable") {
    return `${item.label}: unavailable, no ISL500 data. Skipped.`;
  }

  if (item.status === "failed") {
    return `${item.label}: could not be loaded (${item.message}) Skipped.`;
  }

  const current = snapshot?.currentPosition ?? null;
  let progress = "waiting";

  if (snapshot?.state === "finished") progress = "played";
  else if (current !== null && item.position < current) progress = "played";
  else if (current === item.position) {
    progress = snapshot?.state === "paused" ? "paused" : "playing";
  }

  return `${item.label}: ${item.sign}, ${progress}`;
}

export default function SequencePanel({
  viewport,
}: SequencePanelProps) {
  const [mode, setMode] = useState<InputMode>("text");
  const [textInput, setTextInput] = useState(DEMO_TEXT);
  const [glossInput, setGlossInput] = useState(DEMO_GLOSSES);

  const [translation, setTranslation] =
    useState<TranslationResult | null>(null);

  const [signs, setSigns] = useState<ResolvedSign[] | null>(null);

  // True while something is loaded that the playback controls can drive.
  const [hasPlayback, setHasPlayback] = useState(false);

  // Only the newest load may touch the avatar.
  const request = useRef<AbortController | null>(null);

  const [snapshot, setSnapshot] =
    useState<PlaybackSnapshot | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // ISL500 landmark playback state.
  const [landmarkSign, setLandmarkSign] = useState("Water");
  const [landmarkBusy, setLandmarkBusy] = useState(false);
  const [landmarkError, setLandmarkError] =
    useState<string | null>(null);

  // Both arms by default, so two-handed signs are not cut in half.
  const [landmarkArmMode, setLandmarkArmMode] =
    useState<ArmMode>("both");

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

  useEffect(() => () => request.current?.abort(), []);

  /** Cancels any load in progress and stops the avatar. */
  function beginLoad(): AbortSignal {
    request.current?.abort();
    request.current = new AbortController();

    viewport?.stopLandmarkPlayback();
    setHasPlayback(false);
    setSigns(null);
    setError(null);
    setNotice(null);
    setLandmarkError(null);

    return request.current.signal;
  }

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

      beginLoad();
      setTextInput(result.text);
      setTranslation(null);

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

  // Change the experimental arm selection.
  function handleArmModeChange(value: string) {
    const nextMode = value as ArmMode;

    setLandmarkArmMode(nextMode);

    if (viewport) {
      viewport.setLandmarkArmMode(nextMode);
    }
  }

  // Load and play an ISL500 landmark sequence.
  async function handleLandmarkTest() {
    if (!viewport || landmarkBusy) return;

    const sign = landmarkSign.trim();

    if (!sign) {
      setLandmarkError("Enter a dataset sign name.");
      return;
    }

    const signal = beginLoad();
    setTranslation(null);
    setLandmarkBusy(true);

    try {
      const data = await fetchLandmarks(sign, signal);
      if (signal.aborted) return;

      const loaded = viewport.loadLandmarkSequence(data);

      if (!loaded) {
        throw new Error(
          "Avatar retargeter could not initialize.",
        );
      }

      // Apply the selected arm mode before playback.
      const modeApplied =
        viewport.setLandmarkArmMode(landmarkArmMode);

      if (!modeApplied) {
        throw new Error(
          "Could not apply the selected arm mode.",
        );
      }

      const started = viewport.playLandmarkSequence();

      if (!started) {
        throw new Error(
          "Could not start landmark playback.",
        );
      }

      setHasPlayback(true);
      setNotice(
        `Playing experimental ISL500 landmark sequence: ${data.sign} (${landmarkArmMode} arm mode).`,
      );
    } catch (err) {
      if (signal.aborted) return;
      setLandmarkError(
        err instanceof Error
          ? err.message
          : "Landmark playback failed.",
      );
    } finally {
      setLandmarkBusy(false);
    }
  }

  // Translate text or build a sequence from glosses.
  async function handleBuild() {
    if (!viewport || busy || landmarkBusy) return;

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

    const signal = beginLoad();
    setTranslation(null);
    setBusy(true);

    try {
      let glosses = typedGlosses;

      if (mode === "text") {
        const result = await fetchGloss(text, signal);
        if (signal.aborted) return;

        setTranslation(result);
        glosses = result.glosses;

        if (glosses.length === 0) {
          setNotice("There was nothing to translate in that text.");
          return;
        }
      }

      const catalog = await fetchLandmarkCatalog(signal);
      const resolved = await resolveSigns(
        matchSigns(glosses, catalog),
        fetchLandmarks,
        signal,
      );
      if (signal.aborted) return;

      setSigns(resolved);

      const clips = resolved.flatMap((item) =>
        item.status === "ready"
          ? [{ position: item.position, data: item.data }]
          : [],
      );

      if (clips.length === 0) {
        setNotice("None of these words could be played.");
        return;
      }

      viewport.setLandmarkArmMode(landmarkArmMode);

      if (!viewport.loadLandmarkSequences(clips)) {
        throw new Error("The avatar could not load the signs.");
      }

      setHasPlayback(true);
      viewport.play();
    } catch (err) {
      if (signal.aborted) return;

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

  const speed = snapshot?.speed ?? 1;
  const current = signs?.find(
    (item) => item.position === snapshot?.currentPosition,
  );

  let statusText = "";

  if (hasPlayback && snapshot) {
    if (snapshot.state === "playing") {
      statusText = current
        ? `Playing sign ${current.position + 1} of ${signs?.length}: ${current.sign}`
        : "Playing";
    } else if (snapshot.state === "paused") {
      statusText = "Paused";
    } else if (snapshot.state === "finished") {
      const played = signs?.filter((item) => item.status === "ready").length;
      statusText = signs
        ? `Finished. Played ${played} of ${signs.length}.`
        : "Finished";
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
      <div className="card">
      <h2>1. Speak or type</h2>

      {mode === "text" && (
        <div className="audio-recorder">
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
        className="primary"
        onClick={() => void handleBuild()}
        disabled={!viewport || busy || landmarkBusy}
      >
        {busy ? "Working..." : buildLabel}
      </button>

      {!viewport && (
        <p>Waiting for the avatar to load...</p>
      )}

      {error && (
        <div role="alert" className="panel-error">
          <p>{error}</p>
        </div>
      )}

      {notice && <p role="status">{notice}</p>}
      </div>

      <div className="card">
      <h2>2. Watch the signs</h2>

      {!signs && !hasPlayback && (
        <p className="hint">Your sign sequence and playback controls appear here.</p>
      )}

      {mode === "text" && translation && (
        <MappingReport translation={translation} />
      )}

      {signs && (
        <ol className="gloss-list" aria-label="Sign sequence results">
          {signs.map((item) => {
            const isCurrent =
              snapshot?.currentPosition === item.position &&
              snapshot.state !== "finished";

            return (
              <li
                key={item.position}
                aria-current={isCurrent ? "step" : undefined}
                className={`${isCurrent ? "current" : ""} ${
                  item.status === "ready" ? "" : "missing"
                }`}
              >
                <span className="marker" aria-hidden="true">
                  {isCurrent ? "▶" : item.status === "ready" ? "" : "⚠"}
                </span>
                <span>{describeSign(item, snapshot)}</span>
              </li>
            );
          })}
        </ol>
      )}

      {hasPlayback && (
        <div className="sequence-controls">
          <button type="button" onClick={handlePlayPause}>
            {playButtonLabel(snapshot)}
          </button>

          <button type="button" onClick={() => viewport?.restart()}>
            Restart
          </button>

          <label htmlFor="speed-select">Speed</label>

          <select
            id="speed-select"
            value={speed}
            onChange={(event) =>
              viewport?.setSpeed(Number(event.target.value))
            }
          >
            {SPEED_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {option}x
              </option>
            ))}
          </select>
        </div>
      )}

      <p role="status" aria-live="polite" className="playback-status">
        {statusText}
      </p>
      </div>

      <details className="card">
        <summary>Developer tools</summary>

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

      {/* ISL500 landmark test panel */}
      <section className="landmark-test-panel">
        <h3>Test a single dataset sign</h3>

        <p>
          Load a sign's body landmarks from the ISL500
          dataset and test the avatar's experimental
          arm retargeting.
        </p>

        <label htmlFor="landmark-sign">
          Dataset sign
        </label>

        <input
          id="landmark-sign"
          type="text"
          value={landmarkSign}
          onChange={(event) =>
            setLandmarkSign(event.target.value)
          }
          placeholder="Example: Water"
          disabled={landmarkBusy || busy}
        />

        <label htmlFor="landmark-arm-mode">
          Arm retargeting mode
        </label>

        <select
          id="landmark-arm-mode"
          value={landmarkArmMode}
          onChange={(event) =>
            handleArmModeChange(event.target.value)
          }
          disabled={landmarkBusy || busy}
        >
          <option value="right">Right arm only</option>
          <option value="left">Left arm only</option>
          <option value="both">Both arms</option>
        </select>

        <button
          type="button"
          onClick={() => void handleLandmarkTest()}
          disabled={!viewport || landmarkBusy || busy}
        >
          {landmarkBusy
            ? "Loading..."
            : "Load and Play Dataset Sign"}
        </button>

        {landmarkError && (
          <p role="alert" className="panel-error">
            {landmarkError}
          </p>
        )}

        <p>
          Experimental landmark-driven playback.
          This is not yet validated Indian Sign Language
          animation.
        </p>
      </section>

      </details>
    </section>
  );
}
