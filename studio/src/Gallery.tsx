import { useLayoutEffect, useRef } from "react";
import { type Collection, type Resource, type Run, provenance, title } from "./api";
import { compareHref } from "./Compare";
import { Picture, useRotation } from "./Images";
import { CardMarkStatus, Favorite } from "./Marks";
import {
  filterQuery, type Filters, type GalleryPosition, Link, type Navigate, runHref, withQuery,
} from "./navigation";

const FACETS = [
  { key: "set", label: "Set" },
  { key: "arm", label: "Arm" },
  { key: "prompt", label: "Prompt" },
  { key: "tag", label: "Tag" },
] as const;

function choices(values: (string | null)[]): string[] {
  return Array.from(new Set(values.filter((value): value is string => !!value)))
    .sort((a, b) => a.localeCompare(b));
}

const datePrefix = /^\d{4}-\d{2}-\d{2}/;

function collectionOrder(a: string, b: string): number {
  const first = a.match(datePrefix)?.[0] ?? "";
  const second = b.match(datePrefix)?.[0] ?? "";
  return second.localeCompare(first) || a.localeCompare(b);
}

const shortDate = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });

export function Gallery({
  filters,
  all,
  results,
  collections,
  restore,
  go,
}: {
  filters: Filters;
  all: Resource<Run[]>;
  results: Resource<Run[]>;
  collections: Collection[];
  restore?: GalleryPosition;
  go: Navigate;
}) {
  const rows = all.data ?? [];
  const restored = useRef<GalleryPosition>(undefined);
  const filtered = filterQuery(filters).size > 0;
  const listed = results.data;
  const error = all.error !== undefined || results.error !== undefined;
  const loading = !error && (!all.data || !listed);
  const inSet = filters.set ? rows.filter((run) => run.set === filters.set) : rows;
  const options = {
    set: choices([...collections.map((collection) => collection.name), ...rows.map((run) => run.set)])
      .sort(collectionOrder),
    arm: choices(inSet.map((run) => run.arm)),
    prompt: choices(inSet.map((run) => run.prompt_id)),
    tag: choices(rows.flatMap((run) => run.tags)),
  };

  useLayoutEffect(() => {
    if (!restore || !listed || restored.current === restore) return;
    restored.current = restore;
    window.scrollTo(0, restore.y);
    document.getElementById(`card-${restore.cardId}`)?.focus({ preventScroll: true });
  }, [restore, listed]);

  function apply(key: keyof Filters, value: string) {
    const next = { ...filters, [key]: value };
    if (key === "set") {
      const scope = value ? rows.filter((run) => run.set === value) : rows;
      if (!scope.some((run) => run.arm === next.arm)) next.arm = "";
      if (!scope.some((run) => run.prompt_id === next.prompt)) next.prompt = "";
    }
    go(withQuery("/", filterQuery(next)));
  }

  function clear() {
    go("/");
  }

  const count = listed?.length ?? 0;
  const countText = filtered ? `${count} of ${rows.length} runs` : `${count} ${count === 1 ? "run" : "runs"}`;

  return (
    <>
      <header className="masthead wrap">
        <Link href="/" go={go} className="brand">
          Baumeister <span aria-hidden="true" className="slash">/</span> <span>Studio</span>
        </Link>
        <nav className="review-nav" aria-label="Review desk">
          <Link className="back" href={compareHref(filterQuery(filters))} go={go}>Compare</Link>
          <Link className="back" href={withQuery("/picks", filterQuery(filters))} go={go}>Picks history</Link>
        </nav>
      </header>
      <section className="filters" aria-label="Gallery filters">
        <div className="filter-inner wrap">
          {FACETS.map(({ key, label }) => (
            <div className={`field field-${key}`} key={key}>
              <label htmlFor={`filter-${key}`}>{label}</label>
              <select
                id={`filter-${key}`} value={filters[key]}
                onChange={(event) => apply(key, event.target.value)}
              >
                <option value="">All</option>
                {filters[key] && !options[key].includes(filters[key]) && (
                  <option value={filters[key]}>{filters[key]}</option>
                )}
                {options[key].map((choice) => <option key={choice} value={choice}>{choice}</option>)}
              </select>
            </div>
          ))}
          <button
            className="control filter-favorite"
            aria-pressed={!!filters.favorite}
            onClick={() => apply("favorite", filters.favorite ? "" : "1")}
          >
            <span className="star tiny-star" aria-hidden="true" /> Favorites
          </button>
          <div className="filter-end">
            {filtered && <button className="text-button" onClick={clear}>Clear</button>}
            <span className="count" role="status">
              {loading ? "Loading runs…" : error ? "" : countText}
            </span>
          </div>
        </div>
      </section>
      <main aria-label="Gallery">
        {error ? (
          <div className="message wrap">
            <h1>Couldn’t load runs</h1>
            <button className="control" onClick={() => {
              if (all.error !== undefined) all.retry();
              if (results !== all && results.error !== undefined) results.retry();
            }}>Retry</button>
          </div>
        ) : loading ? (
          <div className="grid wrap" aria-hidden="true">
            {[0, 1, 2, 3, 4].map((index) => (
              <div className="skeleton" key={index}>
                <span className="picture picture-unavailable" />
                <div className="caption"><div /><div /></div>
              </div>
            ))}
          </div>
        ) : !count ? (
          <div className="message wrap">
            {filtered ? (
              <>
                <h1>No runs match these filters</h1>
                <button className="control" onClick={clear}>Clear filters</button>
              </>
            ) : (
              <>
                <h1>No runs indexed</h1>
                <code>baumeister ui import &lt;dir&gt;</code>
              </>
            )}
          </div>
        ) : (
          <div className="grid wrap">
            {listed?.map((run, index) => (
              <Card key={run.id} run={run} filters={filters} go={go} lazy={index >= 5} refreshing={results.refreshing} />
            ))}
          </div>
        )}
      </main>
    </>
  );
}

function Card({ run, filters, go, lazy, refreshing }: {
  run: Run;
  filters: Filters;
  go: Navigate;
  lazy: boolean;
  refreshing: boolean;
}) {
  const { frame, onPointerEnter, onPointerLeave } = useRotation(run.cover, run.rotations);
  const date = new Date(run.created_at);
  const caption = run.set
    ? provenance(run, filters.set)
    : [run.style, Number.isNaN(date.getTime()) ? run.created_at : shortDate.format(date)]
      .filter(Boolean).join(" · ");

  return (
    <div className="card-shell">
      <Link
      className="card"
      href={runHref(run.id, filters)}
      id={`card-${run.id}`}
      cardId={run.id}
      go={go}
      aria-labelledby={`title-${run.id} meta-${run.id}${run.favorite ? ` favorite-${run.id}` : ""}`}
      onPointerEnter={onPointerEnter}
      onPointerLeave={onPointerLeave}
      >
        <Picture src={frame} loading={lazy ? "lazy" : "eager"} />
        <div className="caption">
          <div className="card-title" id={`title-${run.id}`}>{title(run)}</div>
          <div className="card-meta" id={`meta-${run.id}`}>{caption}</div>
          {run.favorite && <span className="sr-only" id={`favorite-${run.id}`}>Favorite</span>}
        </div>
      </Link>
      <Favorite run={run} compact refreshing={refreshing} />
      <CardMarkStatus run={run} />
    </div>
  );
}
