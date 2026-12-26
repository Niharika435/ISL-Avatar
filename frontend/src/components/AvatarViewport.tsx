
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

import { AVATAR_URL } from "../config";
import { loadAvatar } from "../three/avatarLoader";
import { Viewport } from "../three/Viewport";
import { isWebGLAvailable } from "../three/webgl";

type AvatarStatus = "loading" | "ready" | "error";

interface AvatarViewportProps {
  onViewportReady?: (viewport: Viewport | null) => void;
}

export default function AvatarViewport({
  onViewportReady,
}: AvatarViewportProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [webglSupported] = useState(isWebGLAvailable);
  const [status, setStatus] = useState<AvatarStatus>("loading");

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
      setStatus("error");
    }

    const activeViewport = viewport;

    if (activeViewport) {
      loadAvatar(AVATAR_URL)
        .then((avatar) => {
          if (cancelled) return;

          activeViewport.setAvatar(avatar);

          let hasSkinnedMesh = false;

          avatar.model.traverse((object) => {
            if (object instanceof THREE.SkinnedMesh) hasSkinnedMesh = true;
          });

          if (!hasSkinnedMesh) {
            console.error("No skinned mesh found in the avatar.");
            setStatus("error");
            return;
          }

          setStatus("ready");
          onViewportReady?.(activeViewport);
        })
        .catch((err: unknown) => {
          console.error("Avatar failed to load:", err);

          if (!cancelled) {
            setStatus("error");
          }
        });
    }

    return () => {
      cancelled = true;
      onViewportReady?.(null);
      viewport?.dispose();
    };
  }, [webglSupported, onViewportReady]);

  return (
    <section
      aria-label="Avatar viewport"
      className="avatar-viewport"
    >
      <div ref={containerRef} className="avatar-canvas" />

      <p
        role="status"
        aria-live="polite"
        className="avatar-status"
      >
        {status === "loading" &&
          webglSupported &&
          "Loading avatar…"}

        {status === "ready" && "Avatar ready."}
      </p>

      {!webglSupported && (
        <p role="alert" className="avatar-error">
          The 3D avatar could not start because this browser does not
          support WebGL. Try a current Chrome, Edge, Firefox or Safari,
          then reload the page.
        </p>
      )}

      {webglSupported && status === "error" && (
        <div role="alert" className="avatar-error">
          <p>The avatar could not be loaded.</p>

          <button
            type="button"
            onClick={() => window.location.reload()}
          >
            Reload page
          </button>
        </div>
      )}
    </section>
  );
}
