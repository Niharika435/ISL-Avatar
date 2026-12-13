import { useEffect, useRef, useState } from "react";
import { AVATAR_URL, DEMO_CLIP_NAME } from "../config";
import { loadAvatar } from "../three/avatarLoader";
import { Viewport } from "../three/Viewport";
import { isWebGLAvailable } from "../three/webgl";

type AvatarStatus = "loading" | "ready" | "error";

/** The large area where the 3D avatar is shown (PRD FR-019, FR-020, FR-029, FR-030). */
export default function AvatarViewport() {
  const containerRef = useRef<HTMLDivElement>(null);
  const viewportRef = useRef<Viewport | null>(null);
  const [webglSupported] = useState(isWebGLAvailable);
  const [status, setStatus] = useState<AvatarStatus>("loading");
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || !webglSupported) return;

    let cancelled = false;
    let viewport: Viewport | null = null;
    try {
      viewport = new Viewport(container);
      viewport.start();
    } catch (err) {
      console.error("Avatar viewport failed to start:", err);
    }

    const activeViewport = viewport;
    viewportRef.current = activeViewport;
    if (activeViewport) {
      loadAvatar(AVATAR_URL)
        .then((avatar) => {
          if (cancelled) return;
          activeViewport.setAvatar(avatar);
          setStatus("ready");
          if (!activeViewport.playClip(DEMO_CLIP_NAME)) {
            setNotice(`The animation "${DEMO_CLIP_NAME}" was not found in the avatar file.`);
          }
        })
        .catch((err: unknown) => {
          console.error("Avatar failed to load:", err);
          if (!cancelled) setStatus("error");
        });
    }

    return () => {
      cancelled = true;
      viewportRef.current = null;
      viewport?.dispose();
    };
  }, [webglSupported]);

  function handleReplay() {
    if (!viewportRef.current?.playClip(DEMO_CLIP_NAME)) {
      setNotice(`The animation "${DEMO_CLIP_NAME}" was not found in the avatar file.`);
    }
  }

  return (
    <section aria-label="Avatar viewport" className="avatar-viewport">
      <div ref={containerRef} className="avatar-canvas" />

      <p role="status" aria-live="polite" className="avatar-status">
        {status === "loading" && webglSupported && "Loading avatar…"}
        {status === "ready" && !notice && "Avatar ready."}
        {notice}
      </p>

      {status === "ready" && (
        <div className="avatar-controls">
          <button type="button" onClick={handleReplay}>
            Replay animation
          </button>
        </div>
      )}

      {!webglSupported && (
        <p role="alert" className="avatar-error">
          The 3D avatar could not start because this browser does not support WebGL. Try a current Chrome, Edge,
          Firefox or Safari, then reload the page.
        </p>
      )}

      {webglSupported && status === "error" && (
        <div role="alert" className="avatar-error">
          <p>The avatar could not be loaded.</p>
          <button type="button" onClick={() => window.location.reload()}>
            Reload page
          </button>
        </div>
      )}
    </section>
  );
}