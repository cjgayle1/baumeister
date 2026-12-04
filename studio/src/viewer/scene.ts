import { loadResources } from "../../../renderer/src/resources.ts";
import { BACKGROUND, cameraView } from "../../../renderer/src/view.ts";
import { LayerRenderer, type Grid } from "./layers";

export async function loadScene(gridUrl: string, drop: string, signal: AbortSignal) {
  const assets = `/api/assets/${encodeURIComponent(drop)}`;
  const status = await fetch(assets, { signal });
  if (!status.ok) throw new Error("Couldn’t check the asset cache");
  const { available, fetchable }: { available: boolean; fetchable: boolean } = await status.json();
  if (!available) return { kind: "no-assets", fetchable } as const;

  const response = await fetch(gridUrl, { signal });
  if (!response.ok) throw new Error("Couldn’t load the finalized build");
  const grid: Grid = await response.json();
  const { resources } = await loadResources({
    json: async (path) => (await readAsset(path))?.json() ?? null,
    image: async (path) => {
      const response = await readAsset(path);
      if (!response) return null;
      const bitmap = await createImageBitmap(await response.blob(), { colorSpaceConversion: "none" });
      try {
        const canvas = document.createElement("canvas");
        canvas.width = bitmap.width;
        canvas.height = bitmap.height;
        const context = canvas.getContext("2d", { willReadFrequently: true });
        if (!context) throw new Error("Couldn’t decode the block textures");
        context.drawImage(bitmap, 0, 0);
        return context.getImageData(0, 0, canvas.width, canvas.height);
      } finally {
        bitmap.close();
      }
    },
  }, grid.palette);

  async function readAsset(path: string) {
    const url = path.split("/").map(encodeURIComponent).join("/");
    const item = await fetch(`${assets}/${url}`, { signal });
    if (item.status === 404) return null;
    if (!item.ok) throw new Error("Couldn’t read the asset cache");
    return item;
  }

  return { kind: "ready", grid, resources } as const;
}

const HOME = { azimuth: 45, elevation: 30, zoom: 1, x: 0, y: 0 };

export function createScene(
  canvas: HTMLCanvasElement,
  { grid, resources }: Extract<Awaited<ReturnType<typeof loadScene>>, { kind: "ready" }>,
  onError: () => void,
) {
  const context = canvas.getContext("webgl", { alpha: false });
  if (!context) return null;
  const gl: WebGLRenderingContext = context;

  const maxY = grid.size[1];
  let cut = maxY;
  const release = gl.getExtension("WEBGL_lose_context");
  let renderer: LayerRenderer;
  try {
    renderer = new LayerRenderer(gl, grid, resources);
  } catch (error) {
    release?.loseContext();
    throw error;
  }

  let camera = { ...HOME };
  let pending: number | undefined;
  const half = Math.hypot(...grid.size) * 0.55;

  function draw() {
    pending = undefined;
    const pixelRatio = Math.min(window.devicePixelRatio, 2);
    const width = Math.max(1, Math.round(canvas.clientWidth * pixelRatio));
    const height = Math.max(1, Math.round(canvas.clientHeight * pixelRatio));
    if (canvas.width !== width) canvas.width = width;
    if (canvas.height !== height) canvas.height = height;
    const { view, frame } = cameraView(grid.size, { kind: "iso", ...camera });
    view[12] += camera.x;
    view[13] += camera.y;
    renderer.setFrame({ ...frame, half: half / camera.zoom, aspect: width / height });
    gl.clearColor(BACKGROUND.r / 255, BACKGROUND.g / 255, BACKGROUND.b / 255, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    renderer.draw(view, cut);
  }

  function schedule() {
    pending ??= requestAnimationFrame(() => {
      try {
        draw();
      } catch {
        onError();
      }
    });
  }

  function orbit(dx: number, dy: number) {
    camera.azimuth = (camera.azimuth - dx * 0.45) % 360;
    camera.elevation = Math.min(89, Math.max(-89, camera.elevation + dy * 0.45));
    schedule();
  }

  function pan(dx: number, dy: number) {
    const scale = (2 * half) / (camera.zoom * Math.max(1, Math.min(canvas.clientWidth, canvas.clientHeight)));
    camera.x += dx * scale;
    camera.y -= dy * scale;
    schedule();
  }

  function zoom(factor: number) {
    camera.zoom = Math.min(12, Math.max(0.25, camera.zoom * factor));
    schedule();
  }

  function reset() {
    camera = { ...HOME };
    schedule();
  }

  draw();
  const unbind = bindControls(canvas, { orbit, pan, zoom, reset });
  const observer = new ResizeObserver(schedule);
  observer.observe(canvas);
  canvas.addEventListener("webglcontextlost", onError);

  return {
    maxY,
    reset,
    setCut(y: number) {
      cut = y;
      schedule();
    },
    dispose() {
      observer.disconnect();
      unbind();
      canvas.removeEventListener("webglcontextlost", onError);
      if (pending !== undefined) cancelAnimationFrame(pending);
      release?.loseContext();
    },
  };
}

type Point = { x: number; y: number };
type Move = (dx: number, dy: number) => void;

function bindControls(
  canvas: HTMLCanvasElement,
  { orbit, pan, zoom, reset }: { orbit: Move; pan: Move; zoom: (factor: number) => void; reset: () => void },
) {
  const listeners = new AbortController();
  const { signal } = listeners;
  const pointers = new Map<number, Point>();
  const point = (event: PointerEvent): Point => ({ x: event.clientX, y: event.clientY });

  canvas.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 && event.button !== 2) return;
    if (pointers.size === 2) return;
    pointers.set(event.pointerId, point(event));
    canvas.setPointerCapture(event.pointerId);
  }, { signal });

  canvas.addEventListener("pointermove", (event) => {
    const previous = pointers.get(event.pointerId);
    if (!previous) return;
    const current = point(event);
    pointers.set(event.pointerId, current);
    const dx = current.x - previous.x;
    const dy = current.y - previous.y;
    if (pointers.size === 2) {
      const other = [...pointers].find(([id]) => id !== event.pointerId)?.[1];
      if (!other) return;
      const before = Math.hypot(previous.x - other.x, previous.y - other.y);
      const after = Math.hypot(current.x - other.x, current.y - other.y);
      pan(dx / 2, dy / 2);
      zoom(Math.max(1, after) / Math.max(1, before));
    } else if (event.shiftKey || (event.buttons & 2)) {
      pan(dx, dy);
    } else {
      orbit(dx, dy);
    }
  }, { signal });

  for (const type of ["pointerup", "pointercancel", "lostpointercapture"] as const) {
    canvas.addEventListener(type, (event) => pointers.delete(event.pointerId), { signal });
  }
  canvas.addEventListener("contextmenu", (event) => event.preventDefault(), { signal });
  canvas.addEventListener("wheel", (event) => {
    event.preventDefault();
    const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? canvas.clientHeight : 1;
    zoom(Math.exp(-event.deltaY * unit * 0.002));
  }, { signal, passive: false });

  canvas.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    const move = event.shiftKey ? pan : orbit;
    switch (event.key) {
      case "ArrowLeft": move(-24, 0); break;
      case "ArrowRight": move(24, 0); break;
      case "ArrowUp": move(0, -24); break;
      case "ArrowDown": move(0, 24); break;
      case "+": case "=": zoom(1.2); break;
      case "-": zoom(1 / 1.2); break;
      case "Home": reset(); break;
      default: return;
    }
    event.preventDefault();
  }, { signal });

  return () => listeners.abort();
}
