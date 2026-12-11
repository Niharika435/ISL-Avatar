import { useEffect, useRef, useState } from "react";
import { Viewport } from "../three/Viewport";
import { isWebGLAvailable } from "../three/webgl";

/** The large area where the 3D avatar is shown (PRD FR-029). */
export default function AvatarViewport() {
  const containerRef = useRef<HTMLDivElement>(null);
  const [webglSupported] = useState(isWebGLAvailable);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || !webglSupported) return;

    let viewport: Viewport | null = null;
    try {
      viewport = new Viewport(container);
      viewport.start();
    } catch (err) {
      console.error("Avatar viewport failed to start:", err);
    }

    return () => viewport?.dispose();
  }, [webglSupported]);

  return (
    <section aria-label="Avatar viewport" className="avatar-viewport">
      <div ref={containerRef} className="avatar-canvas" />
      {!webglSupported && (
        <p role="alert" className="avatar-error">
          The 3D avatar could not start because this browser does not support WebGL. Try a current Chrome, Edge,
          Firefox or Safari, then reload the page.
        </p>
      )}
    </section>
  );
}