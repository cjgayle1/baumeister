import { useEffect, useEffectEvent, useLayoutEffect, useRef, useState } from "react";
import {
  type Iteration, type Render, type Run, type RunDetail, type Score,
  provenance, readLint, title, useResource,
} from "./api";
import { compareHref } from "./Compare";
import { decodeImage, viewId, viewLabel } from "./Images";
import { FileError, Inspect, readable, TABS, type Tab } from "./Inspection";
import { Favorite, RunMarks } from "./Marks";
import { filterQuery, Link, type Navigate, readFilters } from "./navigation";
import { Remix } from "./Remix";
import { RunHero } from "./viewer/RunHero";

interface Neighbors {
  previous?: string;
  next?: string;
  position?: string;
}

export function RunPage({
  id, url, galleryHref, neighbors, go, catalog, revision,
}: {
  id: string;
  url: URL;
  galleryHref: string;
  neighbors: Neighbors;
  go: Navigate;
  catalog: Run[];
  revision: number;
}) {
  const resource = useResource<RunDetail>(`/api/runs/${encodeURIComponent(id)}`, undefined, revision);
  const main = useRef<HTMLElement>(null);
  const { previous, next, position } = neighbors;

  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
      const element = event.target instanceof Element ? event.target : null;
      if (element?.closest("input, select, textarea, canvas, [contenteditable]")) return;
      const control = element?.closest("a, button, pre, [role=tab], .iteration-strip");
      if (event.key === "Escape") {
        const open = main.current?.querySelectorAll<HTMLDetailsElement>("details[open]");
        const disclosure = element?.closest<HTMLDetailsElement>("details[open]") ?? Array.from(open ?? []).at(-1);
        if (disclosure) {
          event.preventDefault();
          disclosure.open = false;
          disclosure.querySelector("summary")?.focus();
        } else if (!control) {
          event.preventDefault();
          go(galleryHref);
        }
        return;
      }
      if (control || element?.closest("summary")) return;
      const href = event.key === "ArrowLeft" ? previous : event.key === "ArrowRight" ? next : undefined;
      if (href) {
        event.preventDefault();
        go(href);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [previous, next, galleryHref, go]);

  return (
    <>
      <header className="run-nav">
        <nav className="detail-wrap" aria-label="Run navigation">
          <Link href={galleryHref} go={go} className="back">← Gallery</Link>
          <div className="pager">
            <Neighbor href={previous} go={go}>← Previous</Neighbor>
            {position && <span className="position">{position}</span>}
            <Neighbor href={next} go={go}>Next →</Neighbor>
          </div>
        </nav>
      </header>
      <main className="run-body detail-wrap" aria-label="Run details" tabIndex={-1} ref={main}>
        {resource.data ? (
          <RunContent run={resource.data} url={url} go={go} catalog={catalog} refreshing={resource.refreshing} />
        ) :
          resource.error === 404 ? (
            <div className="message"><h1>Run unavailable</h1></div>
          ) : resource.error !== undefined ? (
            <div className="message">
              <h1>Couldn’t load run</h1>
              <button className="control" onClick={resource.retry}>Retry</button>
            </div>
          ) : <div className="hero-well hero-empty" role="status">Loading run…</div>}
      </main>
    </>
  );
}

function Neighbor({ href, go, children }: { href?: string; go: Navigate; children: string }) {
  return href
    ? <Link className="control" href={href} go={go}>{children}</Link>
    : <span className="control neighbor-disabled" role="link" aria-disabled="true">{children}</span>;
}

interface Frame {
  render: Render;
  iteration: Iteration;
}

function renderFor(iteration?: Iteration, id?: string | null): Render | undefined {
  return iteration?.renders.find((render) => viewId(render) === id) ??
    iteration?.renders.find((render) => render.url === iteration.cover);
}

function RunContent({ run, url, go, catalog, refreshing }: {
  run: RunDetail;
  url: URL;
  go: Navigate;
  catalog: Run[];
  refreshing: boolean;
}) {
  const [visible, setVisible] = useState<Frame>();
  const [failed, setFailed] = useState<Frame>();
  const [attempt, setAttempt] = useState(0);
  const params = url.searchParams;
  const filters = readFilters(params);
  const existingTags = [...new Set(catalog.flatMap((item) => item.tags))].sort((a, b) => a.localeCompare(b));
  const rawTab = params.get("tab");
  const tab = TABS.find((item) => item === rawTab) ?? "iterations";
  const iteration = run.iterations.find((item) => String(item.index) === params.get("iteration")) ??
    run.iterations.at(-1);
  const view3d = !!run.schematic && params.get("view") === "3d";
  const stillView = view3d && visible && visible.iteration === iteration
    ? viewId(visible.render) : params.get("view");
  const render = renderFor(iteration, stillView);
  const lint = useResource(iteration?.lint ?? null, readLint);
  const iterationParam = iteration ? String(iteration.index) : null;
  const viewParam = render ? viewId(render) : null;

  function replaceSelection(nextIteration?: Iteration, nextRender?: Render, nextTab = tab, next3D = view3d) {
    // Back can change the browser URL before React commits the new page.
    if (window.location.href !== url.href) return;
    const query = new URLSearchParams(params);
    if (nextIteration) query.set("iteration", String(nextIteration.index));
    else query.delete("iteration");
    if (next3D) query.set("view", "3d");
    else if (nextRender) query.set("view", viewId(nextRender));
    else query.delete("view");
    query.set("tab", nextTab);
    go(`${url.pathname}?${query}`, true);
  }

  const normalize = useEffectEvent(() => replaceSelection(iteration, render));
  useEffect(() => {
    if (params.get("iteration") !== iterationParam || params.get("view") !== (view3d ? "3d" : viewParam) || rawTab !== tab) {
      normalize();
    }
  }, [params, iterationParam, viewParam, view3d, rawTab, tab]);

  const settle = useEffectEvent((frame: Frame, loaded: boolean) => {
    if (loaded) {
      setVisible(frame);
    } else {
      setFailed(frame);
      if (visible) replaceSelection(visible.iteration, visible.render);
    }
  });

  useEffect(() => {
    if (!iteration || !render || render.url === visible?.render.url) return;
    const frame = { render, iteration };
    let active = true;
    void decodeImage(render.url).then(
      () => { if (active) settle(frame, true); },
      () => { if (active) settle(frame, false); },
    );
    return () => { active = false; };
  }, [iteration, render, visible, attempt]);

  function selectFrame(nextIteration: Iteration, nextRender?: Render, next3D = view3d) {
    if (failed) setAttempt((value) => value + 1);
    setFailed(undefined);
    replaceSelection(nextIteration, nextRender, tab, next3D);
  }

  function selectTab(next: Tab, scroll = false) {
    replaceSelection(iteration, render, next);
    if (scroll) {
      requestAnimationFrame(() => document.getElementById(`tab-${next}`)?.focus());
    }
  }

  const shown = render ? visible?.render : undefined;
  const loading = render && render.url !== shown?.url && !failed;
  const summary = lint.data;
  return (
    <>
      <div className="upper">
        <RunHero
          title={title(run)}
          shown={shown}
          loading={!!loading}
          renders={iteration?.renders ?? []}
          onView={(next) => { if (iteration) selectFrame(iteration, next, false); }}
          tools={iteration && (failed ? (
            <FileError name={viewLabel(failed.render)} retry={() => selectFrame(failed.iteration, failed.render)} />
          ) : loading && shown ? (
            <span className="file-state muted" role="status">Loading {viewLabel(render)}…</span>
          ) : null)}
          gridUrl={run.schematic ? `/api/runs/${encodeURIComponent(run.id)}/grid?v=${run.fingerprint}` : null}
          drop={run.drop_name}
          view3d={view3d}
          on3D={() => replaceSelection(iteration, render, tab, !view3d)}
        />
        <div className="run-info">
          {run.set && <p className="provenance">{provenance(run)}</p>}
          <h1>{title(run)}</h1>
          <div className="actions">
            {run.schematic ? (
              <>
                <a className="control download" href={run.schematic} download aria-describedby="schematic-filename">
                  Download .schem
                </a>
                <span className="sr-only" id="schematic-filename">
                  {decodeURIComponent(new URL(run.schematic, url).pathname.split("/").at(-1) ?? "final.schem")}
                </span>
              </>
            ) : <span className="muted">No schematic</span>}
            <Favorite run={run} refreshing={refreshing} />
            <Link className="control" href={compareHref(filterQuery(filters), run.id)} go={go}>Compare</Link>
          </div>
          <Facts run={run} />
          {iteration?.lint ? (
            <button className="lint-short text-button" onClick={() => selectTab("lint", true)}>
              {summary ? (
                <><span className="lint-label">Lint</span> · {summary.clean} checks clean · <span className={summary.findings ? "warning" : ""}>
                  {summary.findings} {summary.findings === 1 ? "finding" : "findings"}
                </span></>
              ) : lint.data === undefined && lint.error === undefined ? "Loading lint…" : "Lint unavailable"}
            </button>
          ) : <p className="lint-short muted">Lint unavailable</p>}
          {run.set && <JudgeScores scores={run.judge_scores} />}
          <RunMarks run={run} existingTags={existingTags} refreshing={refreshing} />
          <Remix run={run} catalog={catalog} filters={filters} go={go} />
        </div>
      </div>
      <Inspect
        tab={tab} onTab={selectTab} iterations={run.iterations} iteration={iteration} lint={lint}
        onIteration={(next) => selectFrame(next, renderFor(next, viewParam))}
      />
    </>
  );
}

const dateTime = new Intl.DateTimeFormat(undefined, {
  year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  timeZoneName: "short",
});

function Facts({ run }: { run: RunDetail }) {
  const built = new Date(run.created_at);
  return (
    <dl className="facts">
      <div><dt>Style</dt><dd>{run.style ?? "Unspecified"}</dd></div>
      <div><dt>Seed</dt><dd>{run.seed_text}</dd></div>
      <div><dt>Drop</dt><dd>{run.drop_name}</dd></div>
      <div><dt>Harness</dt><dd>{run.harness}</dd></div>
      <div>
        <dt>Built</dt>
        <dd>
          <time dateTime={run.created_at}>
            {Number.isNaN(built.getTime()) ? run.created_at : dateTime.format(built)}
          </time>
        </dd>
      </div>
      <div><dt>Iterations</dt><dd>{run.iteration_count}</dd></div>
    </dl>
  );
}

function JudgeScores({ scores }: { scores: Score[] }) {
  if (!scores.length) return <p className="judge judge-empty muted">No judge scores</p>;
  const groups = new Map<string, Score[]>();
  for (const score of scores) {
    const lines = groups.get(score.label) ?? [];
    lines.push(score);
    groups.set(score.label, lines);
  }
  return (
    <details className="judge">
      <summary>Judge scores</summary>
      {[...groups.keys()].sort((a, b) => a.localeCompare(b)).map((label) => (
        <section key={label}>
          <h2 className="score-label">{label}</h2>
          <ul className="score-list">
            {groups.get(label)?.map((score) => (
              <li key={score.line}>
                <div className="readout">
                  <span>{readable(score.line)}</span><span>{score.score} / 5</span>
                </div>
                <p>{score.reason}</p>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </details>
  );
}

export function neighborsFor(rows: Run[] | undefined, id: string, href: (id: string) => string): Neighbors {
  if (!rows) return {};
  const index = rows.findIndex((row) => row.id === id);
  if (index < 0) return {};
  return {
    previous: index > 0 ? href(rows[index - 1].id) : undefined,
    next: index < rows.length - 1 ? href(rows[index + 1].id) : undefined,
    position: `${index + 1} of ${rows.length}`,
  };
}
