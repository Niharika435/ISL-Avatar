import { useState } from "react";
import AvatarViewport from "./components/AvatarViewport";
import ErrorBoundary from "./components/ErrorBoundary";
import SequencePanel from "./components/SequencePanel";
import { APP_NAME } from "./config";
import type { Viewport } from "./three/Viewport";

export default function App() {
  const [viewport, setViewport] = useState<Viewport | null>(null);

  return (
    <ErrorBoundary>
      <header className="app-header">
        <h1>{APP_NAME}</h1>
        <p>Speech and text to Indian Sign Language (ISL500) landmark playback</p>
      </header>

      <main className="layout">
        <div className="layout-avatar">
          <AvatarViewport onViewportReady={setViewport} />
        </div>

        <SequencePanel viewport={viewport} />
      </main>

      <footer className="app-footer">
        Academic prototype, not an accurate ISL translator. Only the arms move;
        fingers and face do not. Word order is not validated ISL grammar.
      </footer>
    </ErrorBoundary>
  );
}
