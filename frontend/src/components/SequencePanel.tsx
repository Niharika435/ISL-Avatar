import { useEffect, useState } from "react";
import { DEMO_GLOSSES, SPEED_OPTIONS } from "../config";
import { ApiError, fetchSequence } from "../services/api";
import { MAX_GLOSSES, parseGlossInput } from "../services/glossInput";
import type { PlaybackSnapshot } from "../three/sequencePlayer";
import type { Viewport } from "../three/Viewport";
import type { PlanItem, SequencePlan } from "../types/sequence";

interface SequencePanelProps {
  viewport: Viewport | null;
}

const REASON_TEXT = {
  no_sign: "no sign in the library",
  no_animation: "sign has no animation",
} as const;

function playButtonLabel(snapshot: PlaybackSnapshot | null): string {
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
    const reason = item.reason ? REASON_TEXT[item.reason] : "unsupported";
    return `No validated sign for ${item.gloss} (${reason}). It is skipped.`;
  }

  return item.validated
    ? item.gloss
    : `${item.gloss}: placeholder, not validated`;
}

export default function SequencePanel({ viewport }: SequencePanelProps) {
  const [input, setInput] = useState(DEMO_GLOSSES);
  const [plan, setPlan] = useState<SequencePlan | null>(null);
  const [snapshot, setSnapshot] = useState<PlaybackSnapshot | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!viewport) return;
    return viewport.subscribePlayback(setSnapshot);
  }, [viewport]);

  async function handleBuild() {
    if (!viewport) return;

    const glosses = parseGlossInput(input);
    setError(null);
    setNotice(null);

    if (glosses.length === 0) {
      setError("Type at least one gloss, for example TEST_WAVE.");
      return;
    }

    if (glosses.length > MAX_GLOSSES) {
      setError(`Too many glosses (${glosses.length}). The limit is ${MAX_GLOSSES}.`);
      return;
    }

    setBusy(true);

    try {
      const newPlan = await fetchSequence(glosses);
      setPlan(newPlan);

      const result = viewport.loadSequence(newPlan.items);

      if (result && result.skippedClips.length > 0) {
        setNotice(
          `These animations are missing from the avatar file and were skipped: ${result.skippedClips.join(", ")}.`,
        );
      }

      if (!result || result.playableCount === 0) {
        setNotice(
          (previous) =>
            previous ?? "None of these glosses has a playable sign.",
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
    plan !== null && plan.items.some((item) => item.status === "ok");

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

  return (
    <section aria-label="Sign sequence" className="sequence-panel">
      <h2>Sign sequence (developer test)</h2>

      <p className="notice">
        Every sign here is an <strong>unvalidated placeholder</strong> using
        generic animations of a test robot. These are{" "}
        <strong>not ISL signs</strong>.
      </p>

      <label htmlFor="gloss-input">
        Glosses (separate with spaces)
      </label>

      <input
        id="gloss-input"
        type="text"
        value={input}
        onChange={(event) => setInput(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter") void handleBuild();
        }}
        spellCheck={false}
      />

      <button
        type="button"
        onClick={() => void handleBuild()}
        disabled={!viewport || busy}
      >
        {busy ? "Building…" : "Build and play"}
      </button>

      {!viewport && <p>Waiting for the avatar to load…</p>}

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

      {plan && (
        <>
          <ol className="gloss-list" aria-label="Gloss sequence">
            {plan.items.map((item) => {
              const isCurrent =
                snapshot?.currentPosition === item.position &&
                snapshot.state !== "idle";

              return (
                <li
                  key={item.position}
                  aria-current={isCurrent ? "step" : undefined}
                  className={`${isCurrent ? "current" : ""} ${
                    item.status === "missing" ? "missing" : ""
                  }`}
                >
                  <span className="marker" aria-hidden="true">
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
              {plan.missing_count === 1 ? " was" : "s were"} not available
              and skipped. Nothing was substituted.
            </p>
          )}

          {playable && (
            <div className="sequence-controls">
              <button type="button" onClick={handlePlayPause}>
                {playButtonLabel(snapshot)}
              </button>

              <button
                type="button"
                onClick={() => viewport?.restart()}
              >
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