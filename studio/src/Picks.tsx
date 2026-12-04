import { createContext, useContext, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { WriteError, useResource, writeJson } from "./api";
import { Link, type Navigate } from "./navigation";

const VERDICTS = ["left", "tie", "right"] as const;
type Verdict = (typeof VERDICTS)[number];
const LABELS = { left: "Left better", tie: "Tie", right: "Right better" };

interface PickIdentity {
  path?: string;
  set?: string | null;
  arm?: string | null;
  prompt_id?: string | null;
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

  return (
    <div className="pick-form">
      <div className="pick-actions" role="group" aria-label="Pick a winner">
        {VERDICTS.map((verdict) => (
          <button
            type="button"
            className={`control pick-action verdict-${verdict}`}
            key={verdict}
            aria-pressed={saved === verdict}
            aria-disabled={!available || !!submitting || needsReload || saved === verdict || undefined}
            onClick={() => void pick(verdict)}
          >{LABELS[verdict]}</button>
        ))}
      </div>
      <details className="pick-note">
        <summary>{note ? "Edit note" : "Add note"}</summary>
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

const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export function PicksHistory({ comparisonHref, go }: { comparisonHref: string; go: Navigate }) {
  const history = useResource<{ picks: Pick[] }>("/api/picks");
  const main = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, []);

  return (
    <>
      <header className="run-nav">
        <nav className="detail-wrap" aria-label="Picks navigation">
          <Link className="back" href={comparisonHref} go={go}>← Compare</Link>
        </nav>
      </header>
      <main className="detail-wrap compare-page" ref={main} tabIndex={-1}>
        <h1>Picks history</h1>
        {history.error !== undefined ? (
          <p className="warning" role="alert">
            Couldn’t load picks. <button className="text-button" onClick={history.retry}>Retry</button>
          </p>
        ) : !history.data ? (
          <p className="muted" role="status">Loading picks…</p>
        ) : !history.data.picks.length ? (
          <p className="muted">No picks recorded</p>
        ) : (
          <ul className="pick-history">
            {[...history.data.picks].reverse().map((pick, index) => {
              const date = new Date(pick.created_at);
              const readableDate = Number.isNaN(date.getTime()) ? pick.created_at : dateTime.format(date);
              return (
                <li key={index}>
                  <div className="pick-history-title">
                    <strong className={`verdict-${pick.verdict}`}>{LABELS[pick.verdict] ?? "Pick"}</strong>
                    <time dateTime={pick.created_at}>{readableDate}</time>
                  </div>
                  <dl>
                    <HistorySide label="Left" run={pick.left} />
                    <HistorySide label="Right" run={pick.right} />
                  </dl>
                  {pick.note && <p>{pick.note}</p>}
                </li>
              );
            })}
          </ul>
        )}
      </main>
    </>
  );
}

function HistorySide({ label, run }: { label: string; run: PickIdentity }) {
  const context = [run.set, run.arm, run.prompt_id].filter(Boolean).join(" · ");
  const statuses = { ok: "OK", gone: "Gone", replaced: "Replaced" };
  return (
    <div>
      <dt>{label}</dt>
      <dd>
        {context && <span>{context}</span>}
        <code>{run.path ?? "Unknown run"}</code>
        <span className={run.status === "ok" ? "muted" : "warning"}>{statuses[run.status]}</span>
      </dd>
    </div>
  );
}
