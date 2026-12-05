import { useEffect, useRef, useState, type ReactNode } from "react";
import { type Render } from "./api";

const DIAGONALS = ["iso_045", "iso_135", "iso_225", "iso_315"];
const DIRECTIONS: Record<string, string> = { n: "north", e: "east", s: "south", w: "west" };

export function decodeImage(url: string): Promise<HTMLImageElement> {
  const image = new Image();
  image.src = url;
  return image.decode().then(() => image);
}

export function Picture({
  src,
  loading,
  children,
}: {
  src: string | null;
  loading?: "lazy" | "eager";
  children?: ReactNode;
}) {
  const [failed, setFailed] = useState<string | null>(null);
  const present = src && src !== failed;
  return (
    <span className={present ? "picture" : "picture picture-unavailable"}>
      {present ? (
        <img src={src} alt="" loading={loading} decoding="async" onError={() => setFailed(src)} />
      ) : (
        <span className="unavailable">Render unavailable</span>
      )}
      {children}
    </span>
  );
}

export function useRotation(cover: string | null, rotations: string[]) {
  const [frame, setFrame] = useState(cover);
  const [hover, setHover] = useState(false);
  const key = rotations.join("\n");
  useEffect(() => {
    if (!hover || !key) return;
    const motion = matchMedia("(any-hover: hover) and (prefers-reduced-motion: no-preference)");
    if (!motion.matches) return;
    const urls = key.split("\n");
    if (urls.length < 2 && urls[0] === cover) return;

    let stopped = false;
    let timer: number;
    const frames = urls.map((url) => decodeImage(url).catch(() => null));
    let cursor = urls.indexOf(cover ?? "");
    async function advance() {
      for (let i = 0; i < frames.length; i++) {
        cursor = (cursor + 1) % frames.length;
        const image = await frames[cursor];
        if (stopped) return;
        if (image) {
          setFrame(urls[cursor]);
          timer = window.setTimeout(advance, 900);
          return;
        }
      }
    }

    function stop() {
      stopped = true;
      window.clearTimeout(timer);
    }
    function onMotionChange() {
      stop();
      setFrame(cover);
      setHover(false);
    }
    timer = window.setTimeout(advance, 650);
    motion.addEventListener("change", onMotionChange);
    return () => {
      stop();
      motion.removeEventListener("change", onMotionChange);
    };
  }, [cover, hover, key]);

  return {
    frame: hover && frame && rotations.includes(frame) ? frame : cover,
    onPointerEnter: (event: { pointerType: string }) => {
      if (event.pointerType === "mouse" || event.pointerType === "pen") {
        setFrame(cover);
        setHover(true);
      }
    },
    onPointerLeave: () => setHover(false),
  };
}

export function viewId(render: Render): string {
  return render.name.replace(/\.png$/, "");
}

type Group = "Angles" | "Cutaways" | "Sections" | "Diagrams" | "Other";

interface View extends Render {
  id: string;
  label: string;
  group: Group | null;
}

function viewFor(render: Render): View {
  const id = viewId(render);
  const item = { ...render, id };
  const iso = /^iso_(\d+)$/.exec(id);
  if (iso) {
    return { ...item, label: `${Number(iso[1])}°`, group: DIAGONALS.includes(id) ? null : "Angles" };
  }
  if (id === "top") return { ...item, label: "Top", group: null };
  const cut = /^cut_y(\d+)$/.exec(id);
  if (cut) return { ...item, label: `Cut at Y ${Number(cut[1])}`, group: "Cutaways" };
  const section = /^sec_([xz])(\d+)_([nesw])$/.exec(id);
  if (section) {
    const [, axis, level, side] = section;
    return {
      ...item,
      label: `Section ${axis.toUpperCase()} ${Number(level)} · ${DIRECTIONS[side]}`,
      group: "Sections",
    };
  }
  const elevation = /^elev_([nesw])$/.exec(id);
  if (elevation) return { ...item, label: `Elevation · ${DIRECTIONS[elevation[1]]}`, group: "Diagrams" };
  const plan = /^plan_y(\d+)$/.exec(id);
  if (plan) return { ...item, label: `Plan at Y ${Number(plan[1])}`, group: "Diagrams" };
  return { ...item, label: id, group: "Other" };
}

export function viewLabel(render: Render): string {
  return viewFor(render).label;
}

export function ViewControls({
  renders,
  active,
  onView,
  children,
}: {
  renders: Render[];
  active?: Render;
  onView: (render: Render) => void;
  children?: ReactNode;
}) {
  const views = renders.map(viewFor);
  const primary = [...DIAGONALS, "top"].flatMap((id) => views.filter((view) => view.id === id));
  const groups: Group[] = ["Angles", "Cutaways", "Sections", "Diagrams", "Other"];
  const extra = groups.map((group) => ({
    group,
    views: views.filter((view) => view.group === group).sort(
      (a, b) => a.id.localeCompare(b.id, undefined, { numeric: true }),
    ),
  })).filter((group) => group.views.length);
  const activeExtra = views.find((view) => view.group && view.url === active?.url);
  const disclosure = useRef<HTMLDetailsElement>(null);
  const moreToggle = useRef<HTMLElement>(null);

  useEffect(() => {
    const closeOnOutsideClick = (event: PointerEvent) => {
      if (disclosure.current?.open && event.target instanceof Node &&
          !disclosure.current.contains(event.target)) {
        disclosure.current.open = false;
      }
    };
    document.addEventListener("pointerdown", closeOnOutsideClick);
    return () => document.removeEventListener("pointerdown", closeOnOutsideClick);
  }, []);

  return (
    <div className="view-tools floating" role="group" aria-label="Render views">
      {primary.map((view) => (
        <button
          key={view.id}
          className={view.id === "top" ? "control" : "control numeric"}
          aria-pressed={view.url === active?.url}
          onClick={() => onView(view)}
        >
          {view.label}
        </button>
      ))}
      {extra.length > 0 && (
        <details className="more" ref={disclosure}>
          <summary className={activeExtra ? "control selected" : "control"} ref={moreToggle}>
            <span className="view-label">{activeExtra?.label ?? "More views"}</span>
          </summary>
          <div className="more-list floating">
            {extra.map(({ group, views: options }) => (
              <div key={group} role="group" aria-label={group}>
                <p className="more-heading">{group}</p>
                {options.map((view) => (
                  <button
                    key={view.id}
                    aria-pressed={view.url === active?.url}
                    onClick={() => {
                      if (disclosure.current) disclosure.current.open = false;
                      moreToggle.current?.focus();
                      onView(view);
                    }}
                  >
                    <span className={group === "Other" ? undefined : "numeric"}>{view.label}</span> <code>{view.id}</code>
                  </button>
                ))}
              </div>
            ))}
          </div>
        </details>
      )}
      {children}
    </div>
  );
}
