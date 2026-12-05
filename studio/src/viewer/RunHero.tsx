import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import type { Render } from "../api";
import { ViewControls, viewLabel } from "../Images";
import type { createScene } from "./scene";
import "./viewer.css";

type Scene = NonNullable<ReturnType<typeof createScene>>;
type Status =
  | { kind: "loading" | "error" | "no-webgl" }
  | { kind: "no-assets"; fetchable: boolean }
  | { kind: "ready"; maxY: number; cut: number };

export function RunHero({
  title, shown, loading, renders, onView, tools, strip, gridUrl, drop, view3d, on3D,
}: {
  title: string;
  shown?: Render;
  loading?: boolean;
  renders: Render[];
  onView: (render: Render) => void;
  tools: ReactNode;
  strip?: ReactNode;
  gridUrl: string | null;
  drop: string;
  view3d: boolean;
  on3D: () => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<Scene | null>(null);
  const [status, setStatus] = useState<Status>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  const showing = view3d && status.kind === "ready";
  const viewerFailed = view3d && status.kind !== "ready" && status.kind !== "loading";

  useLayoutEffect(() => {
    setStatus({ kind: "loading" });
    const element = canvas.current;
    if (!view3d || !gridUrl || !element) return;
    const request = new AbortController();

    async function start(target: HTMLCanvasElement, url: string) {
      try {
        const viewer = await import("./scene");
        if (request.signal.aborted) return;
        const loaded = await viewer.loadScene(url, drop, request.signal);
        if (request.signal.aborted) return;
        if (loaded.kind === "no-assets") {
          setStatus(loaded);
          return;
        }
        const next = viewer.createScene(target, loaded, () => setStatus({ kind: "error" }));
        if (!next) {
          setStatus({ kind: "no-webgl" });
          return;
        }
        scene.current = next;
        setStatus({ kind: "ready", maxY: next.maxY, cut: next.maxY });
      } catch {
        if (!request.signal.aborted) setStatus({ kind: "error" });
      }
    }

    void start(element, gridUrl);
    return () => {
      request.abort();
      scene.current?.dispose();
      scene.current = null;
    };
  }, [view3d, gridUrl, drop, attempt]);

  function setFloor(y: number) {
    if (status.kind !== "ready") return;
    scene.current?.setCut(y);
    setStatus({ ...status, cut: y });
  }

  return (
    <div className={`hero${strip ? " with-iterations" : ""}${showing ? " viewer-active" : ""}`}>
      <div className="hero-content">
        <div className={shown || showing ? "hero-well" : "hero-well hero-empty"}>
          {shown ? (
            <img className="hero-frame" src={shown.url} alt={`${viewLabel(shown)} render of ${title}`} hidden={showing} />
          ) : !showing && (
            <span>{loading ? "Loading render…" : "Render unavailable"}</span>
          )}
          {view3d && (
            <canvas
              key={JSON.stringify([gridUrl, drop, attempt])}
              ref={canvas}
              className="viewer-canvas"
              data-ready={showing}
              aria-label="3D view of the finalized build"
              aria-describedby="viewer-controls"
              aria-hidden={!showing}
              tabIndex={showing ? 0 : -1}
            />
          )}
          {view3d && status.kind === "loading" && (
            <div className="viewer-loading" role="status"><span className="spinner" /> Loading 3D view…</div>
          )}
        </div>
      </div>
      {strip}
      {(tools || viewerFailed) && (
        <div className="hero-status floating">
          {tools}
          {viewerFailed && (
            <div className="muted" role="status">
              {status.kind === "no-assets" && (status.fetchable
                ? <span>Run <code>baumeister assets fetch</code> on the Studio host to load textures.</span>
                : <span>This run was built for drop {drop}. Studio can only show 3D for cached drops.</span>)}
              {status.kind === "no-webgl" && "This browser couldn’t start WebGL."}
              {status.kind === "error" && "Couldn’t load 3D view."}
              <button className="text-button" onClick={() => setAttempt((value) => value + 1)}>Retry</button>
            </div>
          )}
        </div>
      )}
      <ViewControls renders={renders} active={view3d ? undefined : shown} onView={onView}>
        {gridUrl && <button className="control viewer-toggle" aria-pressed={view3d} onClick={on3D}>3D</button>}
      </ViewControls>
      {view3d && status.kind === "ready" && (
        <div className="viewer-controls floating">
          <label className="viewer-floor">
            <span>Floor</span>
            <input
              type="range"
              min={0}
              max={status.maxY}
              value={status.cut}
              aria-valuetext={`Y ${status.cut}`}
              onChange={(event) => setFloor(event.currentTarget.valueAsNumber)}
            />
            <output className="numeric">Y {status.cut}</output>
          </label>
          <button className="control" onClick={() => setFloor(status.maxY)} disabled={status.cut === status.maxY}>
            Full build
          </button>
          <button className="control" onClick={() => scene.current?.reset()}>Reset view</button>
          <span id="viewer-controls" className="sr-only">
            Drag or use arrow keys to orbit. Shift-drag or right-drag to pan.
            Scroll, pinch or use plus and minus to zoom.
          </span>
        </div>
      )}
    </div>
  );
}
