import { useCallback, useEffect, useState, type ComponentPropsWithoutRef } from "react";

import type { Run } from "./api";

export const FILTER_KEYS = ["set", "arm", "prompt", "tag", "favorite"] as const;
export type FilterKey = (typeof FILTER_KEYS)[number];
export type Filters = Record<FilterKey, string>;

export function readFilters(query: URLSearchParams): Filters {
  return {
    set: query.get("set") ?? "",
    arm: query.get("arm") ?? "",
    prompt: query.get("prompt") ?? "",
    tag: query.get("tag") ?? "",
    favorite: query.get("favorite") === "1" ? "1" : "",
  };
}

export function filterQuery(filters: Filters, api = false): URLSearchParams {
  const query = new URLSearchParams();
  for (const key of FILTER_KEYS) {
    if (!filters[key]) continue;
    if (api && key === "prompt") query.set("prompt_id", filters.prompt);
    else if (api && key === "favorite") query.set(key, "true");
    else query.set(key, filters[key]);
  }
  return query;
}

export function withQuery(path: string, query: URLSearchParams): string {
  return query.size ? `${path}?${query}` : path;
}

export function filterHref(filters: Filters, rows: Run[], key: FilterKey, value: string): string {
  const next = { ...filters, [key]: value };
  if (key === "set") {
    const scope = value ? rows.filter((run) => run.set === value) : rows;
    if (!scope.some((run) => run.arm === next.arm)) next.arm = "";
    if (!scope.some((run) => run.prompt_id === next.prompt)) next.prompt = "";
  }
  return withQuery("/", filterQuery(next));
}

export function isShortcut(event: KeyboardEvent): boolean {
  if (
    event.defaultPrevented || event.isComposing || event.keyCode === 229 ||
    event.altKey || event.ctrlKey || event.metaKey || event.shiftKey
  ) return false;
  const focused = document.activeElement;
  return !(focused instanceof HTMLElement &&
    (focused.isContentEditable || focused.closest("input, select, textarea, canvas")));
}

export function runHref(id: string, filters: Filters): string {
  return withQuery(`/runs/${encodeURIComponent(id)}`, filterQuery(filters));
}

export interface GalleryPosition {
  href: string;
  y: number;
  cardId: string;
}

interface LocationState {
  url: URL;
  gallery?: GalleryPosition;
}

function readLocation(): LocationState {
  return { url: new URL(window.location.href), gallery: history.state?.gallery };
}

export function useNavigation() {
  const [location, setLocation] = useState(readLocation);

  useEffect(() => {
    history.scrollRestoration = "manual";
    const onPop = () => setLocation(readLocation());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const go = useCallback((href: string, replace = false, cardId?: string) => {
    const origin = readLocation();
    if (href === origin.url.pathname + origin.url.search) return;
    let gallery = origin.gallery;
    if (cardId) {
      gallery = { href: origin.url.pathname + origin.url.search, y: window.scrollY, cardId };
      history.replaceState({ gallery }, "", origin.url.href);
    } else if (origin.url.pathname === "/") {
      gallery = undefined;
    }
    if (replace) history.replaceState({ gallery }, "", href);
    else history.pushState({ gallery }, "", href);
    setLocation(readLocation());
  }, []);

  return { ...location, go };
}

export type Navigate = ReturnType<typeof useNavigation>["go"];

type LinkProps = ComponentPropsWithoutRef<"a"> & {
  href: string;
  go: Navigate;
  cardId?: string;
};

export function Link({ href, go, cardId, onClick, ...props }: LinkProps) {
  return (
    <a
      {...props}
      href={href}
      onClick={(event) => {
        onClick?.(event);
        if (
          event.defaultPrevented || event.button !== 0 || event.metaKey ||
          event.ctrlKey || event.shiftKey || event.altKey
        ) return;
        event.preventDefault();
        go(href, false, cardId);
      }}
    />
  );
}
