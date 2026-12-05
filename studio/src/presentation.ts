import { useState } from "react";

export function usePreference<T extends string>(key: string, initial: T, choices: readonly T[]) {
  const [value, setValue] = useState<T>(() => {
    try {
      return choices.find((choice) => choice === localStorage.getItem(key)) ?? initial;
    } catch {
      return initial;
    }
  });

  function update(next: T) {
    setValue(next);
    try {
      localStorage.setItem(key, next);
    } catch {
      // Studio also runs in browsers where storage is unavailable.
    }
  }

  return [value, update] as const;
}

const localDate = new Intl.DateTimeFormat(undefined, {
  month: "short", day: "numeric", year: "numeric",
});

const buildTimeOptions = {
  year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  timeZoneName: "short",
} satisfies Intl.DateTimeFormatOptions;

const buildTime = new Intl.DateTimeFormat(undefined, buildTimeOptions);
const lineageTime = new Intl.DateTimeFormat(undefined, {
  ...buildTimeOptions, second: "2-digit",
});

export function formatBuildTime(timestamp: string, includeSeconds = false) {
  const date = new Date(timestamp);
  return Number.isNaN(date.getTime()) ? timestamp : (includeSeconds ? lineageTime : buildTime).format(date);
}

export function groupByDay<T>(items: T[], timestamp: (item: T) => string) {
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);
  const groups = new Map<string, T[]>();
  for (const item of items) {
    const date = new Date(timestamp(item));
    const key = Number.isNaN(date.getTime()) ? "Unknown date" :
      date.toDateString() === today.toDateString() ? "Today" :
      date.toDateString() === yesterday.toDateString() ? "Yesterday" : localDate.format(date);
    const group = groups.get(key) ?? [];
    if (!groups.has(key)) groups.set(key, group);
    group.push(item);
  }
  return [...groups];
}
