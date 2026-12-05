import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import {
  type Collection, type Render, type Resource, type Run, type RunDetail, provenance, title, useResource,
} from "./api";
import {
  CollectionPicker, matchCollections, PromptPicker, RunPicker,
  selectCollection, SIDE_LABEL, SIDES, type Side,
} from "./ComparePickers";
import { Icon } from "./Icon";
import { decodeImage, ViewControls, viewId, viewLabel } from "./Images";
import { Link, type Navigate, readFilters, runHref, withQuery } from "./navigation";
import { PickForm } from "./Picks";

export function compareHref(filters: URLSearchParams, left?: string) {
  const query = new URLSearchParams(filters);
  if (left) query.set("left", left);
  return withQuery("/compare", query);
}

export function Compare({ url, all, collections: catalogSets, go }: {
  url: URL;
  all: Resource<Run[]>;
  collections: Resource<{ collections: Collection[] }>;
  go: Navigate;
}) {
  const main = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, []);

  const query = url.searchParams;
  const collections = query.get("mode") === "sets";
  const rows = all.data ?? [];
  const sets = catalogSets.data?.collections ?? [];
  const matched = matchCollections(rows, sets, query);
  const ids = {
    left: selectedId("left"),
    right: selectedId("right"),
  };

  function selectedId(side: Side) {
    const requested = query.get(side) ?? "";
    if (!collections) return requested;
    const matches = matched.matches[side];
    const previous = rows.find((run) => run.id === requested);
    return matches.find((run) => run.id === requested)?.id ??
      matches.find((run) => run.arm === previous?.arm)?.id ?? matches[0]?.id ?? "";
  }

  function change(apply: (next: URLSearchParams) => void) {
    const next = new URLSearchParams(query);
    apply(next);
    go(withQuery("/compare", next), true);
  }

  function changeMode(setsMode: boolean) {
    if (setsMode === collections) return;
    change((next) => {
      if (collections) {
        next.delete("mode");
        if (ids.left) next.set("left", ids.left);
        else next.delete("left");
        if (ids.right) next.set("right", ids.right);
        else next.delete("right");
      } else {
        next.set("mode", "sets");
        const leftSet = rows.find((item) => item.id === ids.left)?.collection;
        for (const side of SIDES) {
          const run = rows.find((item) => item.id === ids[side]);
          const distinct = side === "left" || run?.collection !== leftSet;
          if (run?.collection && distinct) {
            selectCollection(next, side, run.collection);
            next.set(side, run.id);
            if (run.prompt_id) next.set("comparePrompt", run.prompt_id);
          }
        }
      }
    });
  }

  function reloadCatalog() {
    if (collections) {
      change((next) => {
        if (matched.sets.left) next.set("leftSet", matched.sets.left);
        if (matched.sets.right) next.set("rightSet", matched.sets.right);
        if (matched.prompt) next.set("comparePrompt", matched.prompt);
      });
    }
    all.retry();
    catalogSets.retry();
  }

  function picker(side: Side) {
    const other = side === "left" ? "right" : "left";
    const onRun = (value: string) => change((next) => next.set(side, value));
    return collections
      ? <CollectionPicker
          side={side} sets={sets} value={matched.sets[side]} other={matched.sets[other]}
          matches={matched.matches[side]} selected={ids[side]}
          onSet={(value) => change((next) => selectCollection(next, side, value))} onRun={onRun}
        />
      : <RunPicker side={side} rows={rows} selected={ids[side]} other={ids[other]} onRun={onRun}
          loading={!all.data && all.error === undefined} />;
  }

  return (
    <main className="detail-wrap compare-page" ref={main} tabIndex={-1}>
      <header className="compare-heading">
        <h1>Compare</h1>
        <div className="segmented" role="group" aria-label="Comparison mode">
          <button className="control" aria-pressed={!collections} onClick={() => changeMode(false)}>Runs</button>
          <button className="control" aria-pressed={collections} onClick={() => changeMode(true)}>Collections</button>
        </div>
      </header>
      {(all.error !== undefined || (collections && catalogSets.error !== undefined)) && (
        <p className="warning" role="alert">
          Couldn’t load run choices. <button className="text-button" onClick={reloadCatalog}>Retry</button>
        </p>
      )}
      {collections && matched.prompts.length > 0 && (
        <PromptPicker
          prompts={matched.prompts} prompt={matched.prompt}
          onPrompt={(value) => change((next) => next.set("comparePrompt", value))}
        />
      )}
      {collections && all.data && matched.sets.left && matched.sets.right && !matched.prompts.length && (
        <p className="muted" role="status">These sets have no shared prompt IDs.</p>
      )}
      <Pair
        ids={ids} picker={picker} url={url} go={go} reloadCatalog={reloadCatalog}
        view={query.get("view")} onView={(render) => change((next) => next.set("view", viewId(render)))}
      />
    </main>
  );
}

function useRun(id: string) {
  return useResource<RunDetail>(id ? `/api/runs/${encodeURIComponent(id)}` : null);
}

interface Shot {
  pair: string;
  view: Render;
  left?: Render;
  right?: Render;
}

function Pair({ ids, picker, url, go, view, onView, reloadCatalog }: {
  ids: Record<Side, string>;
  picker: (side: Side) => ReactNode;
  url: URL;
  go: Navigate;
  view: string | null;
  onView: (render: Render) => void;
  reloadCatalog: () => void;
}) {
  const left = useRun(ids.left);
  const right = useRun(ids.right);
  const first = left.data?.iterations.at(-1);
  const second = right.data?.iterations.at(-1);
  const leftRenders = first?.renders ?? [];
  const rightRenders = second?.renders ?? [];
  const rightByView = new Map(rightRenders.map((render) => [viewId(render), render]));
  const shared = leftRenders.filter((render) => rightByView.has(viewId(render)));
  const pair = JSON.stringify([ids.left, ids.right]);
  const [loadedShot, setLoaded] = useState<Shot>();
  const [failedShot, setFailed] = useState<Shot>();
  const loaded = loadedShot?.pair === pair ? loadedShot : undefined;
  const failed = failedShot?.pair === pair ? failedShot : undefined;
  const [attempt, setAttempt] = useState(0);
  const [loadedImages, setLoadedImages] = useState<Partial<Record<Side, string>>>({});
  const next = shared.find((render) => viewId(render) === view) ??
    shared.find((render) => render.url === first?.cover) ?? shared[0];
  const leftShot = next ?? leftRenders.find((render) => render.url === first?.cover);
  const rightShot = next ? rightByView.get(viewId(next)) :
    rightRenders.find((render) => render.url === second?.cover);

  useEffect(() => {
    if (!next || !rightShot) return;
    let current = true;
    const shot = { pair, view: next, left: next, right: rightShot };
    void Promise.all([decodeImage(next.url), decodeImage(rightShot.url)]).then(
      () => { if (current) { setLoaded(shot); setFailed(undefined); } },
      () => { if (current) setFailed(shot); },
    );
    return () => { current = false; };
  }, [pair, next, rightShot, attempt]);

  const paired = !!left.data && !!right.data;
  const sameRun = !!ids.left && ids.left === ids.right;
  const stills = next && loaded ? loaded : { left: leftShot, right: rightShot };
  const imageKey = (side: Side) => `${attempt}:${stills[side]?.url ?? ""}`;
  const ready = paired && !sameRun && !failed && SIDES.every(
    (side) => stills[side] && loadedImages[side] === imageKey(side),
  );
  const filters = readFilters(url.searchParams);

  function reload() {
    setLoaded(undefined);
    setFailed(undefined);
    setLoadedImages({});
    reloadCatalog();
    left.retry();
    right.retry();
  }

  return (
    <div className="compare-desk">
      <div className="compare-grid">
        {SIDES.map((side) => {
          const resource = side === "left" ? left : right;
          const run = resource.data;
          return (
            <section className="compare-side" key={side} data-side={side} aria-label={SIDE_LABEL[side]}>
              <div className="compare-picker">
                <h2>{SIDE_LABEL[side]}</h2>
                {picker(side)}
              </div>
              <ComparePicture
                key={imageKey(side)} id={ids[side]} resource={resource} render={stills[side]}
                onLoad={(loaded) => setLoadedImages((current) => ({
                  ...current, [side]: loaded ? imageKey(side) : undefined,
                }))}
              />
              <div className="compare-caption">
                {run && (
                  <>
                    <Link className="back" href={runHref(run.id, filters)} go={go}>{title(run)}</Link>
                    {run.set && <p className="provenance">{provenance(run)}</p>}
                  </>
                )}
              </div>
            </section>
          );
        })}
      </div>
      {shared.length > 0 && (
        <ViewControls renders={shared} active={loaded?.view ?? (!failed ? next : undefined)} onView={(render) => {
          setFailed(undefined);
          if (render === next) setAttempt((value) => value + 1);
          onView(render);
        }}>
          {failed && (
            <span className="warning file-state" role="status">
              Couldn’t load {viewLabel(failed.view)}.
              <button className="text-button" onClick={() => {
                setFailed(undefined);
                setAttempt((value) => value + 1);
              }}>Retry</button>
            </span>
          )}
        </ViewControls>
      )}
      {paired && !shared.length && <p className="muted">No shared render views.</p>}
      {sameRun && <p className="warning" role="status">Choose two different runs.</p>}
      <PickForm
        key={pair} left={displayed(left.data, stills.left)} right={displayed(right.data, stills.right)}
        available={ready} reload={reload}
      />
    </div>
  );
}

function displayed(run?: RunDetail, image?: Render) {
  if (!run || !image) return undefined;
  const fingerprint = new URL(image.url, window.location.href).searchParams.get("v");
  return fingerprint ? { id: run.id, fingerprint } : undefined;
}

function ComparePicture({ id, resource, render, onLoad }: {
  id: string;
  resource: Resource<RunDetail>;
  render?: Render;
  onLoad: (loaded: boolean) => void;
}) {
  const [failed, setFailed] = useState<Render>();
  const { data, error, retry } = resource;
  if (render && render !== failed && data) {
    return (
      <div className="compare-well">
        <img
          className="hero-frame" src={render.url} alt={`${viewLabel(render)} render of ${title(data)}`}
          onLoad={() => onLoad(true)}
          onError={() => { setFailed(render); onLoad(false); }}
        />
      </div>
    );
  }
  return (
    <div className="compare-well hero-empty">
      {!id ? <span className="compare-placeholder"><Icon name="cube" size={30} />Choose a run</span> : error === 404 ? "Run unavailable" : error !== undefined ? (
        <div className="compare-file-error" role="status">
          Couldn’t load run
          <button className="text-button" onClick={retry}>Retry</button>
        </div>
      ) : !data ? "Loading run…" : "Render unavailable"}
    </div>
  );
}
