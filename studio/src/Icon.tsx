import type { ReactNode } from "react";

const shapes = {
  gallery: <><rect x="3" y="3" width="7" height="7" rx="1.3" /><rect x="14" y="3" width="7" height="7" rx="1.3" /><rect x="3" y="14" width="7" height="7" rx="1.3" /><rect x="14" y="14" width="7" height="7" rx="1.3" /></>,
  star: <path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9L12 3Z" />,
  compare: <><rect x="3" y="5" width="18" height="14" rx="2" /><path d="M12 5v14" /></>,
  picks: <><rect x="5" y="4" width="14" height="17" rx="2" /><path d="M9 4.5V3h6v1.5M9 13l2 2 4-4" /></>,
  folder: <path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" />,
  tag: <><path d="M3 4h8l10 10-7 7L4 11Z" /><circle cx="7.5" cy="8" r="1" /></>,
  rail: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M9 4v16" /></>,
  menu: <path d="M4 6h16M4 12h16M4 18h16" />,
  close: <path d="m6 6 12 12M18 6 6 18" />,
  chevron: <path d="m9 5 7 7-7 7" />,
  left: <path d="M19 12H5m6-6-6 6 6 6" />,
  right: <path d="M5 12h14m-6-6 6 6-6 6" />,
  download: <path d="M12 3v12m-4-4 4 4 4-4M4 16v4h16v-4" />,
  copy: <><rect x="8" y="8" width="12" height="12" rx="2" /><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2" /></>,
  cube: <path d="M12 2.5 21 7.5v9l-9 5-9-5v-9Zm0 10 9-5m-9 5-9-5m9 5v9" />,
  warning: <path d="M12 8v5m0 3v.1M10.3 4.7 3 17.5A1.7 1.7 0 0 0 4.5 20h15a1.7 1.7 0 0 0 1.5-2.5L13.7 4.7a2 2 0 0 0-3.4 0Z" />,
  branch: <><circle cx="6" cy="5" r="2" /><circle cx="6" cy="19" r="2" /><circle cx="18" cy="6" r="2" /><path d="M6 7v10m0-2a12 8 0 0 1 12-7" /></>,
  plus: <path d="M12 5v14M5 12h14" />,
  note: <path d="M5 3h14v12l-6 6H5Zm8 18v-6h6M8 8h8m-8 4h5" />,
  reload: <path d="M20 7v5h-5M4 17v-5h5m10-2a7 7 0 0 0-12-4L4 9m16 6-3 3a7 7 0 0 1-12-4" />,
} satisfies Record<string, ReactNode>;

export function Icon({ name, size = 16, filled = false }: {
  name: keyof typeof shapes;
  size?: number;
  filled?: boolean;
}) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill={filled ? "currentColor" : "none"}
      stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {shapes[name]}
    </svg>
  );
}

export function BrandMark() {
  return (
    <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
      <path d="m14 2 11 6.2L14 14.5 3 8.2Z" fill="var(--accent)" />
      <path d="M3 9.7 13.3 15.6V26L3 20.1Z" fill="#548E51" />
      <path d="m14.7 15.6 10.3-5.9v10.4L14.7 26Z" fill="#345E33" />
    </svg>
  );
}
