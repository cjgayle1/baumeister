import { useLayoutEffect, useRef } from "react";
import { type Collection, type Resource, type Run, provenance, title } from "./api";
import { Icon } from "./Icon";
import { Picture, useRotation } from "./Images";
import { CardMarkStatus, Favorite } from "./Marks";
import {
  filterHref, filterQuery, type Filters, type GalleryPosition, Link, type Navigate, runHref,
} from "./navigation";
import { groupByDay, usePreference } from "./presentation";
import "./gallery.css";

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

const DENSITIES = ["S", "M", "L"] as const;
const densityLabels = { S: "Small", M: "Medium", L: "Large" };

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
  const [density, setDensity] = usePreference("baumeister.gallery.density", "M", DENSITIES);
  const main = useRef<HTMLElement>(null);
  const childCounts = new Map<string, number>();
  for (const run of rows) {
    if (run.parent && run.parent !== run.path) childCounts.set(run.parent, (childCounts.get(run.parent) ?? 0) + 1);
  }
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
    if (!restore) main.current?.focus({ preventScroll: true });
  }, []);

  useLayoutEffect(() => {
    if (!restore || !listed || restored.current === restore) return;
    restored.current = restore;
    window.scrollTo(0, restore.y);
    document.getElementById(`card-${restore.cardId}`)?.focus({ preventScroll: true });
  }, [restore, listed]);

  function apply(key: keyof Filters, value: string) {
    go(filterHref(filters, rows, key, value));
  }

  function clear() {
    go("/");
  }

  const count = listed?.length ?? 0;
  const countText = filtered ? `${count} of ${rows.length} runs` : `${count} ${count === 1 ? "run" : "runs"}`;

  const days = groupByDay(listed ?? [], (run) => run.created_at);
  let cardIndex = 0;

  return (
    <main aria-label="Gallery" tabIndex={-1} ref={main} className="gallery" data-density={density}>
      <header className="filters" aria-label="Gallery toolbar">
        <div className="gallery-toolbar wrap">
          <div className="gallery-heading">
            <h1>{filters.favorite ? "Favorites" : filters.set || "All runs"}</h1>
            <span className="count numeric" role="status">{loading ? "Loading runs…" : error ? "" : countText}</span>
          </div>
          <div className="segmented density-switch" role="group" aria-label="Gallery density">
            {DENSITIES.map((size) => (
              <button key={size} className="control" title={densityLabels[size]} aria-pressed={size === density}
                onClick={() => setDensity(size)}>{size}</button>
            ))}
          </div>
          <div className="filter-inner" role="group" aria-label="Gallery filters">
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
              <Icon name="star" size={14} /> Favorites
            </button>
            {filtered && <button className="text-button clear-filters" onClick={clear}>Clear</button>}
          </div>
        </div>
      </header>
      {error ? (
        <div className="message wrap">
          <h2>Couldn’t load runs</h2>
          <button className="control" onClick={() => {
            if (all.error !== undefined) all.retry();
            if (results !== all && results.error !== undefined) results.retry();
          }}>Retry</button>
        </div>
      ) : loading ? (
        <div className="grid wrap gallery-skeleton" aria-hidden="true">
          {Array.from({ length: 8 }, (_, index) => index).map((index) => (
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
              <h2>No runs match these filters</h2>
              <button className="control" onClick={clear}>Clear filters</button>
            </>
          ) : (
            <>
              <h2>No runs indexed</h2>
              <code>baumeister ui import &lt;dir&gt;</code>
            </>
          )}
        </div>
      ) : (
        <div className="gallery-days wrap">
          {days.map(([day, runs]) => (
            <section className="gallery-day" key={day}>
              <h2>{day}</h2>
              <div className="grid">
                {runs.map((run) => (
                  <Card key={run.id} run={run} filters={filters} go={go} lazy={cardIndex++ >= 8}
                    childCount={childCounts.get(run.path) ?? 0} refreshing={results.refreshing} />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </main>
  );
}

function Card({ run, filters, go, lazy, refreshing, childCount }: {
  run: Run;
  filters: Filters;
  go: Navigate;
  lazy: boolean;
  refreshing: boolean;
  childCount: number;
}) {
  const { frame, onPointerEnter, onPointerLeave } = useRotation(run.cover, run.rotations);
  const date = new Date(run.created_at);
  const caption = [
    run.style,
    run.set ? provenance(run, filters.set) : run.harness,
  ].filter(Boolean).join(" · ");
  const built = Number.isNaN(date.getTime()) ? run.created_at : shortDate.format(date);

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
        <Picture src={frame} loading={lazy ? "lazy" : "eager"}>
          {((run.lint_findings ?? 0) > 0 || childCount > 0) && (
            <span className="card-badges">
              {!!run.lint_findings && <span className="card-badge numeric warning" title="Lint findings"
                aria-label={`${run.lint_findings} lint findings`}><Icon name="warning" size={14} />{run.lint_findings}</span>}
              {!!childCount && <span className="card-badge numeric" title="Remix children"
                aria-label={`${childCount} remix children`}><Icon name="branch" size={14} />{childCount}</span>}
            </span>
          )}
        </Picture>
        <div className="caption">
          <div className="card-title" id={`title-${run.id}`}>{title(run)}</div>
          <div className="card-meta" id={`meta-${run.id}`}>
            {caption}{caption && built && " · "}<time dateTime={run.created_at}>{built}</time>
          </div>
          {run.favorite && <span className="sr-only" id={`favorite-${run.id}`}>Favorite</span>}
        </div>
      </Link>
      <Favorite run={run} compact refreshing={refreshing} />
      <CardMarkStatus run={run} />
    </div>
  );
}
