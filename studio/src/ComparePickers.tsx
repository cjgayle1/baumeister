import { type Collection, type Run, provenance, title } from "./api";

export const SIDES = ["left", "right"] as const;
export type Side = (typeof SIDES)[number];
export const SIDE_LABEL = { left: "Left", right: "Right" };

const SET_KEY = { left: "leftSet", right: "rightSet" } as const;

export function matchCollections(rows: Run[], choices: Collection[], query: URLSearchParams) {
  function collectionId(side: Side) {
    const requested = query.get(SET_KEY[side]) ?? "";
    if (choices.some(({ path }) => path === requested)) return requested;
    const named = choices.filter(({ name }) => name === requested);
    return named.length === 1 ? named[0].path : requested;
  }
  const sets = { left: collectionId("left"), right: collectionId("right") };
  const left = rows.filter((run) => run.collection === sets.left);
  const right = rows.filter((run) => run.collection === sets.right);
  const rightPrompts = new Set(right.map((run) => run.prompt_id));
  const prompts = [...new Set(left.flatMap((run) => run.prompt_id && rightPrompts.has(run.prompt_id)
    ? [run.prompt_id] : []))].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
  const requested = query.get("comparePrompt");
  const prompt = requested && prompts.includes(requested) ? requested : prompts[0] ?? "";
  const matches = {
    left: left.filter((run) => prompt && run.prompt_id === prompt),
    right: right.filter((run) => prompt && run.prompt_id === prompt),
  };
  return { sets, prompts, prompt, matches };
}

export function PromptPicker({ prompts, prompt, onPrompt }: {
  prompts: string[];
  prompt: string;
  onPrompt: (value: string) => void;
}) {
  const index = prompts.indexOf(prompt);
  return (
    <div className="compare-prompts">
      <label className="field">
        Prompt
        <select value={prompt} onChange={(event) => onPrompt(event.target.value)}>
          {prompts.map((id) => <option key={id}>{id}</option>)}
        </select>
      </label>
      <button className="control" disabled={index <= 0} onClick={() => onPrompt(prompts[index - 1])}>
        ← Previous prompt
      </button>
      <button className="control" disabled={index >= prompts.length - 1} onClick={() => onPrompt(prompts[index + 1])}>
        Next prompt →
      </button>
    </div>
  );
}

export function RunPicker({ side, rows, selected, other, onRun, loading }: {
  side: Side;
  rows: Run[];
  loading: boolean;
  selected: string;
  other: string;
  onRun: (id: string) => void;
}) {
  const label = SIDE_LABEL[side];
  const options = rows.map((run) => ({
    run,
    name: [title(run), provenance(run)].filter(Boolean).join(" · "),
    location: run.path.split(/[\\/]/).slice(-2).join("/"),
  }));
  const names = new Map<string, Set<string>>();
  const collisions = new Set<string>();
  for (const { name, location } of options) {
    const locations = names.get(name) ?? new Set<string>();
    if (locations.has(location)) collisions.add(name);
    locations.add(location);
    names.set(name, locations);
  }
  return (
    <label className="field">
      Run
      <select aria-label={`${label} run`} value={selected} onChange={(event) => onRun(event.target.value)}>
        <option value="">Choose a run</option>
        {selected && !rows.some((run) => run.id === selected) && <option value={selected}>{loading ? "Loading run choices…" : "Run unavailable"}</option>}
        {options.map(({ run, name, location }) => (
          <option key={run.id} value={run.id} disabled={run.id === other} title={run.path}>
            {collisions.has(name) ? `${name} · ${run.path}`
              : names.get(name)!.size > 1 ? `${name} · ${location}` : name}
          </option>
        ))}
      </select>
    </label>
  );
}

export function CollectionPicker({ side, sets, value, other, matches, selected, onSet, onRun }: {
  side: Side;
  sets: Collection[];
  value: string;
  other: string;
  matches: Run[];
  selected: string;
  onSet: (id: string) => void;
  onRun: (id: string) => void;
}) {
  const label = SIDE_LABEL[side];
  return (
    <>
      <label className="field">
        Set
        <select aria-label={`${label} set`} value={value} onChange={(event) => onSet(event.target.value)}>
          <option value="">Choose a set</option>
          {value && !sets.some(({ path }) => path === value) && <option value={value}>Set unavailable</option>}
          {sets.map(({ name, path }) => (
            <option key={path} value={path} disabled={path === other}>
              {sets.some((item) => item.path !== path && item.name === name)
                ? `${name} · ${path}` : name}
            </option>
          ))}
        </select>
      </label>
      {matches.length > 1 && (
        <label className="field">
          Arm
          <select aria-label={`${label} arm`} value={selected} onChange={(event) => onRun(event.target.value)}>
            {matches.map((run) => (
              <option key={run.id} value={run.id}>
                {matches.some((item) => item.id !== run.id && item.arm === run.arm)
                  ? `${run.arm ?? "Unspecified"} · ${run.path}` : run.arm ?? "Unspecified"}
              </option>
            ))}
          </select>
        </label>
      )}
    </>
  );
}

export function selectCollection(query: URLSearchParams, side: Side, value: string) {
  query.set(SET_KEY[side], value);
  query.delete(side);
}
