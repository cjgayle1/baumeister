import { createContext, useContext, useEffect, useEffectEvent, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { type Run, WriteError, useResource, writeJson } from "./api";
import { Icon } from "./Icon";
import { Picture } from "./Images";
import { isShortcut, Link, type Navigate } from "./navigation";
import { groupByDay } from "./presentation";

const VERDICTS = ["left", "tie", "right"] as const;
type Verdict = (typeof VERDICTS)[number];
const LABELS = { left: "Left better", tie: "Tie", right: "Right better" };
const SHORTCUTS = new Map<string, Verdict>(VERDICTS.map((verdict, index) => [String(index + 1), verdict]));

interface PickIdentity {
  path?: string;
  set?: string | null;
  arm?: string | null;
  prompt_id?: string | null;
  fingerprint?: string;
  status: "ok" | "gone" | "replaced";
}

interface Pick {
  left: PickIdentity;
  right: PickIdentity;
  verdict: Verdict;
  note: string;
  created_at: string;
}

interface DisplayedRun {
  id: string;
  fingerprint: string;
}

interface PickRequest {
  left: DisplayedRun;
  right: DisplayedRun;
  note: string;
  verdict: Verdict;
}

const PickContext = createContext<{
  submitting?: Verdict;
  saved?: string;
  submit: (body: PickRequest) => Promise<void>;
} | null>(null);

function uuid() {
  // randomUUID is unavailable when Studio is served over plain HTTP on a LAN.
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = [...bytes].map((byte) => byte.toString(16).padStart(2, "0")).join("");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

export function PickProvider({ children }: { children: ReactNode }) {
  const pending = useRef(false);
  const retryKeys = useRef(new Map<string, string>());
  const [submitting, setSubmitting] = useState<Verdict>();
  const [saved, setSaved] = useState<string>();

  async function submit(body: PickRequest) {
    const signature = JSON.stringify(body);
    if (pending.current || saved === signature) return;
    pending.current = true;
    setSubmitting(body.verdict);
    const key = retryKeys.current.get(signature) ?? uuid();
    retryKeys.current.set(signature, key);
    try {
      await writeJson("/api/picks", "POST", { ...body, idempotency_key: key });
      retryKeys.current.delete(signature);
      setSaved(signature);
    } catch (failure) {
      if (failure instanceof WriteError && failure.status < 500) retryKeys.current.delete(signature);
      throw failure;
    } finally {
      pending.current = false;
      setSubmitting(undefined);
    }
  }

  return <PickContext.Provider value={{ submitting, saved, submit }}>{children}</PickContext.Provider>;
}

export function PickForm({ left, right, available, reload }: {
  left?: DisplayedRun;
  right?: DisplayedRun;
  available: boolean;
  reload: () => void;
}) {
  const [note, setNote] = useState("");
  const { submitting, saved: savedSignature, submit } = useContext(PickContext)!;
  const [error, setError] = useState("");
  const [needsReload, setNeedsReload] = useState(false);
  const saved = VERDICTS.find((verdict) => savedSignature === JSON.stringify({ left, right, note, verdict }));

  async function pick(verdict: Verdict) {
    if (!available || !left || !right || submitting || needsReload || saved === verdict) return;
    setError("");
    try {
      await submit({ left, right, note, verdict });
    } catch (failure) {
      if (failure instanceof WriteError && (failure.status === 404 || failure.status === 409)) {
        setNeedsReload(true);
        setError(failure.status === 404 ? "One of these runs is no longer available. Reload or choose a different run." : failure.message);
      } else {
        const reason = failure instanceof Error ? failure.message : "Request failed";
        setError(`Couldn’t save pick. ${reason}`);
      }
    }
  }

  const shortcutPick = useEffectEvent((verdict: Verdict) => { void pick(verdict); });
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.repeat || !isShortcut(event) || document.querySelector("dialog[open]")) return;
      const verdict = SHORTCUTS.get(event.key);
      if (!verdict) return;
      event.preventDefault();
      shortcutPick(verdict);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="pick-form floating">
      <p className="pick-question">Which build is better?</p>
      <div className="pick-actions" role="group" aria-label="Pick a winner">
        {VERDICTS.map((verdict, index) => (
          <button
            type="button"
            className={`control pick-action verdict-${verdict}`}
            key={verdict}
            aria-pressed={saved === verdict}
            aria-disabled={!available || !!submitting || needsReload || saved === verdict || undefined}
            aria-keyshortcuts={String(index + 1)}
            onClick={() => void pick(verdict)}
          >{LABELS[verdict]}</button>
        ))}
      </div>
      <details className="pick-note">
        <summary className="control"><Icon name="note" size={14} />{note ? "Edit note" : "Add note"}</summary>
        <label>
          Note
          <textarea value={note} readOnly={!!submitting} rows={3} onChange={(event) => setNote(event.target.value)} />
        </label>
      </details>
      {error ? (
        <div className="pick-status warning" role="alert">
          {error}
          {needsReload && (
            <button className="text-button" onClick={() => {
              setNeedsReload(false);
              setError("");
              reload();
            }}>Reload comparison</button>
          )}
        </div>
      ) : (
        <p className="pick-status muted" role="status">
          {submitting ? "Saving pick…" : saved ? "Pick saved" : ""}
        </p>
      )}
    </div>
  );
}

const time = new Intl.DateTimeFormat(undefined, { timeStyle: "short" });

export function PicksHistory({ comparisonHref, rows, go }: { comparisonHref: string; rows: Run[]; go: Navigate }) {
  const history = useResource<{ picks: Pick[] }>("/api/picks");
  const main = useRef<HTMLElement>(null);
  const catalog = new Map(rows.map((run) => [run.path, run]));
  const days = groupByDay([...(history.data?.picks ?? [])].reverse(), (pick) => pick.created_at);
  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, []);

  return (
    <main className="detail-wrap picks-page" ref={main} tabIndex={-1}>
      <header className="picks-heading">
        <Link className="back" href={comparisonHref} go={go} aria-label="← Compare">
          <Icon name="left" /> Compare
        </Link>
        <div className="compare-heading">
          <h1>Picks history</h1>
          <button className="control" onClick={history.retry}><Icon name="reload" /> Reload</button>
        </div>
      </header>
      {history.error !== undefined ? (
        <p className="warning" role="alert">
          Couldn’t load picks. <button className="text-button" onClick={history.retry}>Retry</button>
        </p>
      ) : !history.data ? (
        <p className="muted" role="status">Loading picks…</p>
      ) : !days.length ? (
        <div className="picks-empty">
          <Icon name="picks" size={26} />
          <p>No picks recorded</p>
          <Link className="control" href={comparisonHref} go={go}><Icon name="compare" /> Compare builds</Link>
        </div>
      ) : days.map(([day, picks]) => (
        <section className="history-day" key={day}>
          <h2>{day}</h2>
          <ul className="pick-history">
            {picks.map((pick, index) => {
              const date = new Date(pick.created_at);
              const readableTime = Number.isNaN(date.getTime()) ? pick.created_at : time.format(date);
              return (
                <li key={index}>
                  <dl className="history-builds">
                    <HistorySide label="Left" run={pick.left} match={catalog.get(pick.left.path ?? "")} />
                    <HistorySide label="Right" run={pick.right} match={catalog.get(pick.right.path ?? "")} />
                  </dl>
                  <div className="pick-history-title">
                    <strong className={`verdict-pill verdict-${pick.verdict}`}>{LABELS[pick.verdict] ?? "Pick"}</strong>
                    <time dateTime={pick.created_at}>{readableTime}</time>
                  </div>
                  {pick.note && <p className="history-note">{pick.note}</p>}
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </main>
  );
}

function HistorySide({ label, run, match }: { label: string; run: PickIdentity; match?: Run }) {
  const context = [run.set, run.arm, run.prompt_id].filter(Boolean).join(" · ");
  const statuses = { ok: "OK", gone: "Gone", replaced: "Replaced" };
  const cover = run.status === "ok" && match?.fingerprint === run.fingerprint ? match?.cover : null;
  const path = run.path ?? "Unknown run";
  return (
    <div>
      <dt>{label}</dt>
      <dd>
        {cover ? <Picture src={cover} loading="lazy" /> :
          <span className="history-placeholder"><Icon name="cube" size={20} /></span>}
        <div className="history-build-info">
          {context && <span title={context}>{context}</span>}
          <code title={path}>{path.split(/[\\/]/).slice(-2).join("/") || path}</code>
          <span className="build-status">{statuses[run.status]}</span>
        </div>
      </dd>
    </div>
  );
}
