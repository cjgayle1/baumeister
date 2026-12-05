import { useLayoutEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { byNewest, type Collection, type Run, useResource } from "./api";
import { Compare } from "./Compare";
import { Gallery } from "./Gallery";
import { MarkProvider } from "./Marks";
import { filterQuery, Link, readFilters, runHref, useNavigation, withQuery } from "./navigation";
import { PickProvider, PicksHistory } from "./Picks";
import { Shell } from "./Shell";
import { neighborsFor, RunPage } from "./RunPage";
import "@fontsource-variable/inter/index.css";
import "./studio.css";
import "./marks.css";
import "./compare.css";

async function readRuns(response: Response): Promise<Run[]> {
  const result: { runs: Run[] } = await response.json();
  return byNewest(result.runs);
}

function App() {
  const [revision, setRevision] = useState(0);
  return (
    <MarkProvider onSaved={() => setRevision((value) => value + 1)}>
      <PickProvider><Studio revision={revision} /></PickProvider>
    </MarkProvider>
  );
}

function Studio({ revision }: { revision: number }) {
  const { url, go, gallery } = useNavigation();
  const filters = readFilters(url.searchParams);
  const query = filterQuery(filters);
  const galleryHref = withQuery("/", query);
  const all = useResource("/api/runs", readRuns, revision);
  const filtered = useResource(query.size ? withQuery("/api/runs", filterQuery(filters, true)) : null, readRuns, revision);
  const results = query.size ? filtered : all;
  const collections = useResource<{ collections: Collection[] }>("/api/collections");
  const restore = gallery?.href === galleryHref ? gallery : undefined;

  useLayoutEffect(() => {
    if (url.pathname === "/" && !restore) window.scrollTo(0, 0);
  }, [url.pathname, galleryHref, restore]);

  const id = /^\/runs\/([A-Za-z0-9_-]+)\/?$/.exec(url.pathname)?.[1];
  let page;
  if (url.pathname === "/") {
    page = (
      <Gallery
        filters={filters} all={all} results={results}
        collections={collections.data?.collections ?? []} restore={restore} go={go}
      />
    );
  } else if (url.pathname === "/compare") {
    page = <Compare url={url} all={all} collections={collections} go={go} />;
  } else if (url.pathname === "/picks") {
    page = <PicksHistory comparisonHref={withQuery("/compare", url.searchParams)} rows={all.data ?? []} go={go} />;
  } else if (id) {
    page = (
      <RunPage
        key={id} id={id} url={url} galleryHref={galleryHref}
        neighbors={neighborsFor(results.data, id, (next) => runHref(next, filters))}
        catalog={all.data ?? []}
        revision={revision}
        go={go}
      />
    );
  } else {
    page = (
      <main className="message wrap">
        <h1>Page unavailable</h1>
        <Link href={galleryHref} go={go} className="control">← Gallery</Link>
      </main>
    );
  }

  return (
    <Shell url={url} filters={filters} rows={all.data} collections={collections.data?.collections ?? []} go={go}>
      {page}
    </Shell>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
