import { useRef, useState } from "react";
import { type Run, type RunDetail, type RunLink } from "./api";
import { CopyButton } from "./CopyButton";
import { Icon } from "./Icon";
import { Picture } from "./Images";
import { type Filters, Link, type Navigate, runHref } from "./navigation";
import { formatBuildTime } from "./presentation";
import "./remix.css";

export function Remix({ run, catalog, filters, go }: {
  run: RunDetail;
  catalog: Run[];
  filters: Filters;
  go: Navigate;
}) {
  const [showAll, setShowAll] = useState(false);
  const code = useRef<HTMLElement>(null);
  const { remix_command: command, remix_unavailable: unavailable, parent_run: parent, children } = run;

  function relationLink(ref: RunLink) {
    const related = catalog.find((item) => item.id === ref.id);
    const label = ref.prompt?.trim() ? ref.prompt : related?.name ?? "Untitled run";
    const metaId = related && `lineage-meta-${ref.id}`;
    return (
      <Link className="lineage-link" href={runHref(ref.id, filters)} go={go}
        aria-label={label} aria-describedby={metaId}>
        {related?.cover ? <Picture src={related.cover} loading="lazy" /> :
          <span className="lineage-placeholder"><Icon name="cube" /></span>}
        <span className="lineage-caption">
          <span className="lineage-prompt">{label}</span>
          {related && (
            <span className="lineage-meta" id={metaId}>
              <time dateTime={related.created_at}>{formatBuildTime(related.created_at, true)}</time>
              {" · "}<span className="numeric">{related.iteration_count} {related.iteration_count === 1 ? "iteration" : "iterations"}</span>
            </span>
          )}
        </span>
        <Icon name="chevron" size={14} />
      </Link>
    );
  }

  return (
    <details className="judge remix">
      <summary>Remix</summary>
      {command ? (
        <div className="code-shell remix-command">
          <pre tabIndex={0} aria-label="Remix command"><code ref={code}>{command}</code></pre>
          <CopyButton source={command} code={code} label="Copy remix command" />
        </div>
      ) : <p className="muted">{unavailable}</p>}
      {(parent || children.length > 0) && <h2 className="section-heading lineage-heading">Lineage</h2>}
      {parent && (
        <div className="remix-family">
          <h2>Parent</h2>
          {parent.exists ? relationLink(parent) : <span className="muted">
            {parent.prompt?.trim() ? `${parent.prompt} (gone)` : "Gone"}
          </span>}
        </div>
      )}
      {children.length > 0 && (
        <div className="remix-family">
          <h2>Children</h2>
          <ul>{(showAll ? children : children.slice(0, 10))
            .map((child) => <li key={child.id}>{relationLink(child)}</li>)}</ul>
          {!showAll && children.length > 10 && (
            <button className="text-button" onClick={() => setShowAll(true)}>Show all {children.length}</button>
          )}
        </div>
      )}
    </details>
  );
}
