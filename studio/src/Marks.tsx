import {
  createContext, useContext, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode, type RefObject,
} from "react";
import { type Marks, type Run, title, writeJson } from "./api";
import { Icon } from "./Icon";

interface MarkWrite {
  saving: boolean;
  message: string;
  failed?: boolean;
  saved?: Marks;
}

type MarkChanges = Partial<Pick<Marks, "favorite" | "note"> & {
  add_tags: string[];
  remove_tags: string[];
}>;

interface MarkStore {
  writes: Record<string, MarkWrite>;
  save: (run: Run, changes: MarkChanges) => Promise<boolean>;
}

const NOTE_LIMIT = 4096;
const PYTHON_WHITESPACE = /^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/g;

const MarkContext = createContext<MarkStore | null>(null);

export function MarkProvider({ onSaved, children }: { onSaved: () => void; children: ReactNode }) {
  const [writes, setWrites] = useState<MarkStore["writes"]>({});
  const pending = useRef(new Set<string>());

  function report(id: string, write: MarkWrite) {
    setWrites((current) => ({ ...current, [id]: write }));
  }

  async function save({ id }: Run, changes: MarkChanges) {
    if (pending.current.has(id)) return false;
    pending.current.add(id);
    report(id, { saving: true, message: "Saving…" });
    try {
      const saved = await writeJson<Marks>(`/api/runs/${encodeURIComponent(id)}/marks`, "PUT", changes);
      report(id, { saving: false, message: "Saved", saved });
      onSaved();
      return true;
    } catch (error) {
      const reason = error instanceof Error ? error.message : "Request failed";
      report(id, { saving: false, failed: true, message: `Couldn’t save marks. ${reason}` });
      return false;
    } finally {
      pending.current.delete(id);
    }
  }

  return <MarkContext.Provider value={{ writes, save }}>{children}</MarkContext.Provider>;
}

function useMarks(run: Run, refreshing = false) {
  const { writes, save } = useContext(MarkContext)!;
  const write = writes[run.id];
  const busy = refreshing || !!write?.saving;
  return {
    write,
    marks: refreshing && write?.saved ? write.saved : run,
    busy,
    save: (changes: MarkChanges) => busy ? Promise.resolve(false) : save(run, changes),
  };
}

export function Favorite({
  run, compact = false, refreshing, buttonRef,
}: {
  run: Run;
  compact?: boolean;
  buttonRef?: RefObject<HTMLButtonElement | null>;
  refreshing: boolean;
}) {
  const { busy, marks, save } = useMarks(run, refreshing);
  return (
    <button
      ref={buttonRef}
      type="button"
      className={compact ? "favorite-mark" : "control mark-favorite"}
      aria-label={compact ? `Favorite ${title(run)}` : "Favorite"}
      aria-keyshortcuts={compact ? undefined : "F"}
      aria-pressed={marks.favorite}
      aria-disabled={busy || undefined}
      onClick={() => void save({ favorite: !marks.favorite })}
    >
      <Icon name="star" filled={marks.favorite} />
      {!compact && "Favorite"}
    </button>
  );
}

export function CardMarkStatus({ run }: { run: Run }) {
  const { write } = useMarks(run);
  return <span className={write?.failed ? "warning card-mark-error" : "sr-only"} role={write?.failed ? "alert" : undefined}>
    {write?.failed ? write.message : ""}
  </span>;
}

export function RunMarks({ run, existingTags, refreshing }: {
  run: Run;
  existingTags: string[];
  refreshing: boolean;
}) {
  const { write, busy, marks, save } = useMarks(run, refreshing);
  const [tagEdit, setTagEdit] = useState<string | null>(null);
  const [noteEdit, setNoteEdit] = useState<string | null>(null);
  const tagButton = useRef<HTMLButtonElement>(null);
  const noteButton = useRef<HTMLButtonElement>(null);
  const tag = tagEdit?.replace(PYTHON_WHITESPACE, "") ?? "";
  const noteLength = [...(noteEdit ?? "")].length;
  const noteTooLong = noteLength > NOTE_LIMIT;
  const newTag = !!tag && !marks.tags.includes(tag);

  function closeTag() {
    setTagEdit(null);
    requestAnimationFrame(() => tagButton.current?.focus());
  }

  function closeNote() {
    setNoteEdit(null);
    requestAnimationFrame(() => noteButton.current?.focus());
  }

  async function addTag(event: FormEvent) {
    event.preventDefault();
    if (newTag && await save({ add_tags: [tag] })) closeTag();
  }

  async function saveNote(event: FormEvent) {
    event.preventDefault();
    if (noteEdit !== null && !noteTooLong && await save({ note: noteEdit })) closeNote();
  }

  function cancelWithEscape(event: KeyboardEvent, close: () => void) {
    if (event.key !== "Escape" || busy) return;
    event.preventDefault();
    close();
  }

  return (
    <section className="run-marks" aria-label="Marks">
      <div className="mark-tags">
        <h2 className="section-heading">Tags</h2>
        {marks.tags.length > 0 && (
          <ul aria-label="Tags">
            {marks.tags.map((value) => (
              <li key={value}>
                {value}
                <button
                  type="button" aria-label={`Remove tag ${value}`} aria-disabled={busy || undefined}
                  onClick={() => void save({ remove_tags: [value] })}
                >×</button>
              </li>
            ))}
          </ul>
        )}
        {tagEdit === null ? (
          <button className="text-button" ref={tagButton} onClick={() => setTagEdit("")}><Icon name="plus" size={14} /> Add tag</button>
        ) : (
          <form className="mark-form" onSubmit={addTag} onKeyDown={(event) => cancelWithEscape(event, closeTag)}>
            <input
              autoFocus aria-label="Tag" list="existing-tags" value={tagEdit}
              onChange={(event) => setTagEdit(event.target.value)} readOnly={busy}
            />
            <datalist id="existing-tags">
              {existingTags.filter((value) => !marks.tags.includes(value)).map((value) => (
                <option key={value} value={value} />
              ))}
            </datalist>
            <button className="control" aria-disabled={busy || !newTag} type="submit">Add</button>
            <button type="button" className="text-button" aria-disabled={busy} onClick={() => {
              if (!busy) closeTag();
            }}>Cancel</button>
          </form>
        )}
      </div>
      {noteEdit === null ? (
        <div className="mark-note">
          <h2 className="section-heading">Note</h2>
          {marks.note && <p>{marks.note}</p>}
          <button className="text-button" ref={noteButton} onClick={() => setNoteEdit(marks.note)}>
            {marks.note ? "Edit note" : "Add note"}
          </button>
        </div>
      ) : (
        <form className="mark-form note-form" onSubmit={saveNote} onKeyDown={(event) => cancelWithEscape(event, closeNote)}>
          <label>
            Note
            <textarea autoFocus rows={3} aria-describedby="mark-note-count" aria-invalid={noteTooLong || undefined} value={noteEdit} readOnly={busy} onChange={(event) => setNoteEdit(event.target.value)} />
          </label>
          <span id="mark-note-count" className={noteTooLong ? "warning" : "muted"}>
            {noteLength} / {NOTE_LIMIT} characters
          </span>
          <button className="control" disabled={busy || noteTooLong} type="submit">Save</button>
          <button type="button" className="text-button" aria-disabled={busy} onClick={() => {
            if (!busy) closeNote();
          }}>Cancel</button>
        </form>
      )}
      <p className={write?.failed ? "mark-status warning" : "mark-status muted"} role="status">{write?.message}</p>
    </section>
  );
}
