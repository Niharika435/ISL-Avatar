import { Component, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

/** Shows a reload message instead of a blank page if rendering fails. */
export default class ErrorBoundary extends Component<Props, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;

    return (
      <div role="alert" className="card">
        <p>Something went wrong. Reload the page to continue.</p>
        <button type="button" onClick={() => window.location.reload()}>
          Reload page
        </button>
      </div>
    );
  }
}
