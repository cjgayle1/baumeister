import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import type { Collection, Run } from "./api";
import { BrandMark, Icon } from "./Icon";
import { filterHref, filterQuery, type Filters, Link, type Navigate, withQuery } from "./navigation";
import { usePreference } from "./presentation";
import "./shell.css";

export function Shell({ url, filters, rows, collections, go, children }: {
  url: URL;
  filters: Filters;
  rows?: Run[];
  collections: Collection[];
  go: Navigate;
  children: ReactNode;
}) {
  const [rail, setRail] = usePreference("baumeister.sidebar", "expanded", ["expanded", "collapsed"]);
  const [menuLocation, setMenuLocation] = useState<URL>();
  const sheet = useRef<HTMLDialogElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  // Unmount the modal before the destination's layout effects restore focus.
  const menu = menuLocation === url;
  const collapsed = rail === "collapsed";
  const galleryPage = url.pathname === "/";
  const runPage = url.pathname.startsWith("/runs/");
  const comparePage = url.pathname === "/compare";
  const picksPage = url.pathname === "/picks";
  const page = comparePage ? "Compare" : picksPage ? "Picks" :
    galleryPage ? filters.favorite ? "Favorites" : "Gallery" : "Run details";
  const tags = new Map<string, number>();
  const sets = new Map<string, number>();
  const folders = new Set(collections.map(({ root }) => root));
  for (const { name, run_count } of collections) {
    sets.set(name, (sets.get(name) ?? 0) + run_count);
  }
  let favorites = 0;
  for (const run of rows ?? []) {
    folders.add(run.root);
    if (run.favorite) favorites++;
    for (const tag of run.tags) tags.set(tag, (tags.get(tag) ?? 0) + 1);
  }
  const topTags = [...tags].sort(([a, first], [b, second]) => second - first || a.localeCompare(b)).slice(0, 10);
  if (filters.tag && tags.has(filters.tag) && !topTags.some(([tag]) => tag === filters.tag)) {
    topTags.push([filters.tag, tags.get(filters.tag)!]);
  }
  const reviewQuery = comparePage || picksPage ? url.searchParams : filterQuery(filters);
  const links = [
    { title: "Gallery", glyph: "gallery", href: galleryPage ? "/" : withQuery("/", filterQuery(filters)), active: (galleryPage || runPage) && !filters.favorite },
    { title: "Favorites", glyph: "star", href: "/?favorite=1", active: (galleryPage || runPage) && !!filters.favorite, count: rows && favorites },
    { title: "Compare", glyph: "compare", href: withQuery("/compare", reviewQuery), active: comparePage },
    { title: "Picks", glyph: "picks", href: withQuery("/picks", reviewQuery), active: picksPage },
  ] as const;

  useLayoutEffect(() => {
    const dialog = sheet.current;
    if (!menu || !dialog) return;
    dialog.showModal();
    const desktop = matchMedia("(min-width: 900px)");
    const closeOnDesktop = () => { if (desktop.matches) dialog.close(); };
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, [menu]);

  function contents(mobile: boolean) {
    const close = mobile ? () => sheet.current?.close() : undefined;
    return (
      <>
        <div className="sidebar-head">
          <Link className="studio-brand" aria-label="Baumeister Studio" href="/" go={go} onClick={close}>
            <BrandMark />
            <span>Baumeister <span>Studio</span></span>
          </Link>
          {mobile ? (
            <button className="icon-button" aria-label="Close menu" onClick={close}><Icon name="close" /></button>
          ) : (
            <button className="icon-button rail-toggle" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={() => setRail(collapsed ? "expanded" : "collapsed")}><Icon name="rail" /></button>
          )}
        </div>
        <div className="sidebar-scroll">
          <nav className="sidebar-nav" aria-label="Studio navigation">
            {links.map((link) => (
              <Link key={link.title} href={link.href} go={go} onClick={close} title={link.title}
                aria-label={link.title === "Picks" ? "Picks history" : link.title}
                aria-current={link.active ? runPage ? "location" : "page" : undefined}>
                <Icon name={link.glyph} size={18} />
                <span className="sidebar-label">{link.title}</span>
                {"count" in link && link.count !== undefined && <span className="sidebar-count numeric">{link.count}</span>}
              </Link>
            ))}
          </nav>
          {sets.size > 0 && (
            <section className="sidebar-facets sidebar-collections">
              <h2>Collections</h2>
              {[...sets].map(([name, count]) => (
                <Link key={name} href={filterHref(filters, rows ?? [], "set", name)} go={go} onClick={close}
                  title={name} aria-current={galleryPage && filters.set === name ? "true" : undefined}>
                  <Icon name="folder" />
                  <span className="sidebar-label">{name}</span>
                  <span className="sidebar-count numeric">{count}</span>
                </Link>
              ))}
            </section>
          )}
          {topTags.length > 0 && (
            <section className="sidebar-facets">
              <h2>Tags</h2>
              {topTags.map(([tag, count]) => (
                <Link key={tag} href={filterHref(filters, rows ?? [], "tag", tag)} go={go} onClick={close}
                  title={tag} aria-current={galleryPage && filters.tag === tag ? "true" : undefined}>
                  <Icon name="tag" />
                  <span className="sidebar-label">{tag}</span>
                  <span className="sidebar-count numeric">{count}</span>
                </Link>
              ))}
            </section>
          )}
        </div>
        {rows && <footer className="sidebar-footer numeric">
          <span>{rows.length} {rows.length === 1 ? "run" : "runs"}</span>
          <span>{folders.size} {folders.size === 1 ? "folder" : "folders"}</span>
        </footer>}
      </>
    );
  }

  return (
    <div className={collapsed ? "studio-shell rail-collapsed" : "studio-shell"}>
      <aside className="sidebar">{contents(false)}</aside>
      <header className="mobile-bar">
        <Link aria-label="Baumeister Studio" href="/" go={go}><BrandMark /></Link>
        <span>{page}</span>
        <button className="icon-button" aria-label="Open menu" aria-expanded={menu} ref={menuButton}
          onClick={() => setMenuLocation(url)}><Icon name="menu" size={20} /></button>
      </header>
      {menu && (
        <dialog className="sidebar-sheet" aria-label="Studio menu" ref={sheet}
          onClick={(event) => { if (event.target === event.currentTarget) sheet.current?.close(); }}
          onClose={() => {
            setMenuLocation(undefined);
            if (document.activeElement === document.body) menuButton.current?.focus({ preventScroll: true });
          }}>
          <div className="sheet-content">{contents(true)}</div>
        </dialog>
      )}
      <div className="workspace">{children}</div>
    </div>
  );
}
