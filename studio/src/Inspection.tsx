import { Component, useLayoutEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import {
  type Coordinates, type Iteration, type LintReport, type Resource, readBlueprint, useResource,
} from "./api";
import { CopyButton } from "./CopyButton";
import { Picture } from "./Images";

export const TABS = ["iterations", "blueprint", "lint"] as const;
export type Tab = (typeof TABS)[number];

const TAB_LABELS: Record<Tab, string> = {
  iterations: "Iterations", blueprint: "Blueprint", lint: "Lint",
};

export function Inspect({
  tab, onTab, iterations, iteration, onIteration, lint,
}: {
  tab: Tab;
  onTab: (next: Tab) => void;
  iterations: Iteration[];
  iteration?: Iteration;
  onIteration: (next: Iteration) => void;
  lint: Resource<LintReport | null>;
}) {
  const [focusedTab, setFocusedTab] = useState<Tab | null>(null);
  const tabButtons = useRef<Partial<Record<Tab, HTMLButtonElement>>>({});

  function moveFocus(event: KeyboardEvent, index: number) {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    let next: Tab;
    switch (event.key) {
      case "ArrowLeft": next = TABS[(index + TABS.length - 1) % TABS.length]; break;
      case "ArrowRight": next = TABS[(index + 1) % TABS.length]; break;
      case "Home": next = TABS[0]; break;
      case "End": next = TABS[TABS.length - 1]; break;
      default: return;
    }
    event.preventDefault();
    setFocusedTab(next);
    tabButtons.current[next]?.focus();
  }

  const panels: Record<Tab, ReactNode> = {
    iterations: <Iterations rows={iterations} active={iteration} onSelect={onIteration} />,
    blueprint: <Blueprint key={iteration?.blueprint} url={iteration?.blueprint ?? null} />,
    lint: <Lint key={iteration?.lint} report={lint} available={!!iteration?.lint} />,
  };

  return (
    <>
      <div
        className="detail-tabs"
        role="tablist"
        aria-label="Run inspection"
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setFocusedTab(null);
        }}
      >
        {TABS.map((id, index) => (
          <button
            key={id}
            type="button"
            id={`tab-${id}`}
            role="tab"
            aria-selected={tab === id}
            aria-controls={`panel-${id}`}
            tabIndex={(focusedTab ?? tab) === id ? 0 : -1}
            ref={(element) => {
              if (element) tabButtons.current[id] = element;
            }}
            onFocus={() => setFocusedTab(id)}
            onKeyDown={(event) => moveFocus(event, index)}
            onClick={() => onTab(id)}
          >
            {TAB_LABELS[id]}
          </button>
        ))}
      </div>
      {TABS.map((id) => (
        <section
          key={id}
          className="tab-panel"
          role="tabpanel"
          id={`panel-${id}`}
          aria-labelledby={`tab-${id}`}
          hidden={tab !== id}
          tabIndex={0}
        >
          {tab === id && (
            <PanelBoundary key={iteration?.index} name={TAB_LABELS[id]}>{panels[id]}</PanelBoundary>
          )}
        </section>
      ))}
    </>
  );
}

class PanelBoundary extends Component<{ name: string; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    return this.state.failed
      ? <p className="warning" role="alert">Couldn’t display {this.props.name}</p>
      : this.props.children;
  }
}

export function Iterations({
  rows, active, onSelect, vertical = false,
}: {
  rows: Iteration[];
  active?: Iteration;
  onSelect: (next: Iteration) => void;
  vertical?: boolean;
}) {
  const strip = useRef<HTMLDivElement>(null);
  const current = useRef<HTMLButtonElement>(null);

  useLayoutEffect(() => {
    const button = current.current;
    const track = strip.current;
    if (!button || !track) return;
    const buttonBox = button.getBoundingClientRect();
    const trackBox = track.getBoundingClientRect();
    if (vertical) {
      if (buttonBox.top < trackBox.top) track.scrollTop += buttonBox.top - trackBox.top - 4;
      if (buttonBox.bottom > trackBox.bottom) track.scrollTop += buttonBox.bottom - trackBox.bottom + 4;
      return;
    }
    if (buttonBox.left < trackBox.left) track.scrollLeft += buttonBox.left - trackBox.left - 4;
    if (buttonBox.right > trackBox.right) track.scrollLeft += buttonBox.right - trackBox.right + 4;
  }, [active, vertical]);

  if (!rows.length) return <p className="muted">No iterations recorded</p>;

  return (
    <div className={vertical ? "iteration-strip stage-iterations" : "iteration-strip"} ref={strip}
      role={vertical ? "group" : undefined} aria-label={vertical ? "Stage iterations" : undefined}>
      {rows.map((row) => (
        <button
          className="iteration-item numeric"
          key={row.index}
          ref={row === active ? current : null}
          aria-pressed={row === active}
          aria-label={vertical ? `Show step ${String(row.index).padStart(2, "0")}` : undefined}
          title={vertical ? `Iteration ${String(row.index).padStart(2, "0")}` : undefined}
          onClick={() => onSelect(row)}
        >
          <Picture src={row.cover} loading="lazy" />
          <span>{vertical ? "" : "Iteration "}{String(row.index).padStart(2, "0")}</span>
        </button>
      ))}
    </div>
  );
}

const PYTHON_WORDS = new Set(
  "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield".split(" "),
);
const PYTHON_TOKENS = /(?<comment>#[^\n]*)|(?<string>(?:\b(?:br|rb|fr|rf|r|f|b|u))?(?:"""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'))|(?<number>\b0[xbo][a-f\d_]+\b|(?:\b\d[\d_]*(?:\.[\d_]*)?|\.\d[\d_]*)(?:e[+-]?\d[\d_]*)?j?)|(?<word>\b[A-Za-z_]\w*)/gi;

function pythonLines(source: string): ReactNode[][] {
  const lines: ReactNode[][] = [[]];
  function append(text: string, kind?: string) {
    const parts = text.split("\n");
    parts.forEach((part, index) => {
      if (index) lines.push([]);
      const line = lines[lines.length - 1];
      if (part) line.push(kind ? <span className={`syntax-${kind}`} key={line.length}>{part}</span> : part);
    });
  }

  let cursor = 0;
  for (const match of source.matchAll(PYTHON_TOKENS)) {
    append(source.slice(cursor, match.index));
    const groups = match.groups;
    const kind = groups?.comment ? "comment" : groups?.string ? "string" :
      groups?.number ? "number" : PYTHON_WORDS.has(match[0]) ? "keyword" : undefined;
    append(match[0], kind);
    cursor = match.index + match[0].length;
  }
  append(source.slice(cursor));
  if (lines.length > 1 && !lines.at(-1)?.length) lines.pop();
  return lines;
}

function Blueprint({ url }: { url: string | null }) {
  const file = useResource(url, readBlueprint);
  const code = useRef<HTMLElement>(null);
  if (!url) return <p className="muted">Blueprint unavailable</p>;
  if (file.error !== undefined) return <FileError name="blueprint" retry={file.retry} />;
  if (file.data === undefined) return <p className="muted" role="status">Loading blueprint…</p>;
  const source = file.data;
  const lines = pythonLines(source);
  const endsWithNewline = source.endsWith("\n");

  return (
    <div className="code-shell">
      <div className="file-label">
        <span>blueprint.py</span>
        <CopyButton source={source} code={code} label="Copy" />
      </div>
      <pre tabIndex={0} aria-label="Python blueprint" className="blueprint-code">
        <code ref={code}>
          {lines.map((line, index) => (
            <span className="code-line" key={index}>
              <span className="line-no" aria-hidden="true" data-line={index + 1} />
              {line}
              {(index < lines.length - 1 || endsWithNewline) && "\n"}
            </span>
          ))}
          {/* A final inline box keeps Chromium from trimming the last newline in a selection. */}
          {endsWithNewline && <span className="code-end" aria-hidden="true" />}
        </code>
      </pre>
    </div>
  );
}

export function FileError({ name, retry }: { name: string; retry: () => void }) {
  return (
    <span className="file-state" role="status">
      <span className="warning">Couldn’t load {name}</span>
      <button className="text-button" onClick={retry}>Retry</button>
    </span>
  );
}

export function readable(name: string): string {
  const text = name.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function checkName(name: string): string {
  return name === "off_palette_blocks" ? "Off-palette blocks" : readable(name);
}

function formatCoords({ x, y, z }: Coordinates): string {
  return `(${x}, ${y}, ${z})`;
}

const percent = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 1 });

function Lint({ report, available }: { report: Resource<LintReport | null>; available: boolean }) {
  if (!available) return <p className="muted">Lint unavailable</p>;
  if (report.error !== undefined) return <FileError name="lint" retry={report.retry} />;
  if (report.data === undefined) return <p className="muted" role="status">Loading lint…</p>;
  if (report.data === null) return <p className="warning" role="status">Invalid lint report</p>;
  const { checks, raw, carve } = report.data;
  const entries = Object.entries(checks);
  const found = entries.filter(([, check]) => check.count > 0);
  const clean = entries.filter(([, check]) => check.count === 0);

  return (
    <div className="lint-panel">
      {found.map(([name, check]) => (
        <details className="check" key={name}>
          <summary>
            {checkName(name)}
            <b className="numeric">{check.count} {check.unit}</b>
          </summary>
          {check.first.length ? (
            <>
              <p className="sample-label">Sample locations</p>
              <ul className="locations">
                {check.first.map((finding, index) => (
                  <li key={index}>
                    <code>{finding.blueprint ? "Finalized " : ""}{formatCoords(finding)}</code>
                    {finding.blueprint && <code> · Blueprint {formatCoords(finding.blueprint)}</code>}
                    <span>{finding.detail}</span>
                  </li>
                ))}
              </ul>
            </>
          ) : <p className="sample-label">No sample locations recorded</p>}
        </details>
      ))}
      {clean.length > 0 && (
        <details className="clean">
          <summary className="numeric">Clean checks ({clean.length})</summary>
          <ul>{clean.map(([name]) => <li key={name}>{checkName(name)}</li>)}</ul>
        </details>
      )}
      {(raw || carve) && (
        <p className="lint-totals numeric">
          {raw && <>Raw placement {percent.format(raw.share)} · ceiling {percent.format(raw.ceiling)}</>}
          {raw?.over && <span className="warning"> · Over limit</span>}
          {raw && carve && " · "}
          {carve && <>Carve share {percent.format(carve.share)}</>}
        </p>
      )}
    </div>
  );
}
