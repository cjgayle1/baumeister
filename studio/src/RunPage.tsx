import { useEffect, useEffectEvent, useLayoutEffect, useRef, useState, type RefObject } from "react";
import {
  type Iteration, type Render, type Run, type RunDetail, type Score,
  provenance, readLint, title, useResource,
} from "./api";
import { compareHref } from "./Compare";
import { CopyButton } from "./CopyButton";
import { Icon } from "./Icon";
import { decodeImage, viewId, viewLabel } from "./Images";
import { FileError, Inspect, Iterations, readable, TABS, type Tab } from "./Inspection";
import { Favorite, RunMarks } from "./Marks";
import { filterHref, filterQuery, isShortcut, Link, type Navigate, readFilters } from "./navigation";
import { formatBuildTime } from "./presentation";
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
  const favorite = useRef<HTMLButtonElement>(null);
  const { previous, next, position } = neighbors;

  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (!isShortcut(event) || document.querySelector("dialog[open]")) return;
      const element = event.target instanceof Element ? event.target : null;
      if (event.key.toLowerCase() === "f" && favorite.current) {
        event.preventDefault();
        if (!event.repeat) favorite.current.click();
        return;
      }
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

  const run = resource.data;
  const filters = readFilters(url.searchParams);
  const shortId = run?.prompt_id ?? run?.path.split(/[\\/]/).at(-1) ?? id.slice(-8);

  return (
    <>
      <header className="run-nav">
        <nav className="detail-wrap" aria-label="Run navigation">
          <div className="breadcrumbs">
            <Link href={galleryHref} go={go} className="back" aria-label="← Gallery">
              <Icon name="left" /> Gallery
            </Link>
            {run?.set && (
              <>
                <Icon name="chevron" size={12} />
                <Link href={filterHref(filters, catalog, "set", run.set)} go={go}>{run.set}</Link>
              </>
            )}
            <Icon name="chevron" size={12} />
            <code title={shortId}>{shortId}</code>
          </div>
          <div className="pager">
            <Neighbor href={previous} go={go} direction="left" />
            {position && <span className="position numeric">{position}</span>}
            <Neighbor href={next} go={go} direction="right" />
          </div>
        </nav>
      </header>
      <main className="run-body" aria-label="Run details" tabIndex={-1} ref={main}>
        {resource.data ? (
          <RunContent run={resource.data} url={url} go={go} catalog={catalog} refreshing={resource.refreshing} favorite={favorite} />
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

function Neighbor({ href, go, direction }: { href?: string; go: Navigate; direction: "left" | "right" }) {
  const label = direction === "left" ? "Previous" : "Next";
  const accessible = direction === "left" ? "← Previous" : "Next →";
  const content = <><Icon name={direction} /><span>{label}</span></>;
  return href
    ? <Link className={`control pager-${direction}`} href={href} go={go} aria-label={accessible} title={label}>{content}</Link>
    : <span className={`control pager-${direction} neighbor-disabled`} role="link" aria-label={accessible} aria-disabled="true">{content}</span>;
}

interface Frame {
  render: Render;
  iteration: Iteration;
}

function renderFor(iteration?: Iteration, id?: string | null): Render | undefined {
  return iteration?.renders.find((render) => viewId(render) === id) ??
    iteration?.renders.find((render) => render.url === iteration.cover);
}

function RunContent({ run, url, go, catalog, refreshing, favorite }: {
  run: RunDetail;
  url: URL;
  go: Navigate;
  catalog: Run[];
  refreshing: boolean;
  favorite: RefObject<HTMLButtonElement | null>;
}) {
  const prompt = useRef<HTMLHeadingElement>(null);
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
  const onIteration = (next: Iteration) => selectFrame(next, renderFor(next, viewParam));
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
          strip={run.iterations.length > 1 ?
            <Iterations rows={run.iterations} active={iteration} onSelect={onIteration} vertical /> : undefined}
          drop={run.drop_name}
          view3d={view3d}
          on3D={() => replaceSelection(iteration, render, tab, !view3d)}
        />
        <aside className="run-info" aria-label="Run inspector">
          {run.set && <p className="provenance">{provenance(run)}</p>}
          <div className="prompt-heading">
            <h1 ref={prompt}>{title(run)}</h1>
            <CopyButton source={title(run)} code={prompt} label="Copy prompt" quiet />
          </div>
          <div className="actions">
            {run.schematic ? (
              <>
                <a className="control download" href={run.schematic} download aria-describedby="schematic-filename">
                  <Icon name="download" /> Download .schem
                </a>
                <span className="sr-only" id="schematic-filename">
                  {decodeURIComponent(new URL(run.schematic, url).pathname.split("/").at(-1) ?? "final.schem")}
                </span>
              </>
            ) : <span className="muted">No schematic</span>}
            <Favorite run={run} refreshing={refreshing} buttonRef={favorite} />
            <Link className="control" href={compareHref(filterQuery(filters), run.id)} go={go}><Icon name="compare" /> Compare</Link>
          </div>
          <h2 className="section-heading facts-heading">Details</h2>
          <Facts run={run} />
          {iteration?.lint ? (
            <button className="lint-short text-button numeric" onClick={() => selectTab("lint", true)}>
              {summary ? (
                <><span className={summary.findings ? "lint-dot has-findings" : "lint-dot"} aria-hidden="true" /><span className="lint-label">Lint</span> · {summary.clean} checks clean · <span className={summary.findings ? "warning" : ""}>
                  {summary.findings} {summary.findings === 1 ? "finding" : "findings"}
                </span></>
              ) : lint.data === undefined && lint.error === undefined ? "Loading lint…" : "Lint unavailable"}
            </button>
          ) : <p className="lint-short muted">Lint unavailable</p>}
          {run.set && <JudgeScores scores={run.judge_scores} />}
          <RunMarks run={run} existingTags={existingTags} refreshing={refreshing} />
          <Remix run={run} catalog={catalog} filters={filters} go={go} />
        </aside>
      </div>
      <div className="inspection detail-wrap">
        <Inspect tab={tab} onTab={selectTab} iterations={run.iterations} iteration={iteration} lint={lint}
          onIteration={onIteration} />
      </div>
    </>
  );
}

function Facts({ run }: { run: RunDetail }) {
  return (
    <dl className="facts">
      <div><dt>Style</dt><dd>{run.style ?? "Unspecified"}</dd></div>
      <div><dt>Seed</dt><dd className="numeric">{run.seed_text}</dd></div>
      <div><dt>Drop</dt><dd>{run.drop_name}</dd></div>
      <div><dt>Harness</dt><dd>{run.harness}</dd></div>
      <div>
        <dt>Built</dt>
        <dd>
          <time dateTime={run.created_at}>
            {formatBuildTime(run.created_at)}
          </time>
        </dd>
      </div>
      <div><dt>Iterations</dt><dd className="numeric">{run.iteration_count}</dd></div>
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
                  <span>{readable(score.line)}</span><span className="numeric">{score.score} / 5</span>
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
