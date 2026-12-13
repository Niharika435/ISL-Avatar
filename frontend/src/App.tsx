import { useState } from "react";
import AvatarViewport from "./components/AvatarViewport";
import SequencePanel from "./components/SequencePanel";
import { APP_NAME } from "./config";
import type { Viewport } from "./three/Viewport";

export default function App() {
  const [viewport, setViewport] = useState<Viewport | null>(null);

  return (
    <main>
      <h1>{APP_NAME}</h1>

      <div className="layout">
        <div className="layout-avatar">
          <AvatarViewport onViewportReady={setViewport} />
        </div>

        <SequencePanel viewport={viewport} />
      </div>
    </main>
  );
}