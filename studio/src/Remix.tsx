import { useRef, useState } from "react";
import { type Run, type RunDetail, type RunLink } from "./api";
import { CopyButton } from "./CopyButton";
import { type Filters, Link, type Navigate, runHref } from "./navigation";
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

  function runLabel(ref: RunLink) {
    return ref.prompt?.trim() ? ref.prompt : catalog.find((item) => item.id === ref.id)?.name ?? "Untitled run";
  }

  function relationLink(ref: RunLink) {
    return <Link href={runHref(ref.id, filters)} go={go}>{runLabel(ref)}</Link>;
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
