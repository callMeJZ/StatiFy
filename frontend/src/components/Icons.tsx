import type { ReactNode, SVGProps } from "react";

export type IconName = "grid" | "plus" | "folder" | "database" | "file" | "bookmark" | "book" | "help" | "search" | "menu" | "chevron" | "arrow" | "upload" | "edit" | "spark" | "chart" | "user" | "close" | "check" | "trash";

const paths: Record<IconName, ReactNode> = {
  grid: <><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></>,
  plus: <><path d="M12 5v14M5 12h14" /></>,
  folder: <path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10H3V7Z" />,
  database: <><ellipse cx="12" cy="5" rx="8" ry="3" /><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" /></>,
  file: <><path d="M6 2h8l5 5v14a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1Z" /><path d="M14 2v6h5M8 13h8M8 17h6" /></>,
  bookmark: <path d="M6 3h12v18l-6-4-6 4V3Z" />,
  book: <><path d="M12 5c-2.3-1.4-5.5-1.8-9-1v16c3.5-.8 6.7-.4 9 1 2.3-1.4 5.5-1.8 9-1V4c-3.5-.8-6.7-.4-9 1ZM12 5v16" /></>,
  help: <><circle cx="12" cy="12" r="9" /><path d="M9.5 9a2.5 2.5 0 1 1 4.3 1.7L12 12.5V14M12 17h.01" /></>,
  search: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5" /></>,
  menu: <path d="M4 6h16M4 12h16M4 18h16" />,
  chevron: <path d="m9 6 6 6-6 6" />,
  arrow: <path d="M4 20 20 4M9 4h11v11" />,
  upload: <><path d="M12 16V3m-5 5 5-5 5 5" /><path d="M4 15v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5" /></>,
  edit: <><path d="m4 16-.5 4.5L8 20l11-11-4-4L4 16ZM13.5 6.5l4 4" /><path d="M4 4h6" /></>,
  spark: <><path d="m12 2 1.9 6.1L20 10l-6.1 1.9L12 18l-1.9-6.1L4 10l6.1-1.9L12 2ZM19 17l.7 2.3L22 20l-2.3.7L19 23l-.7-2.3L16 20l2.3-.7L19 17Z" /></>,
  chart: <><path d="M4 20V4M4 20h16" /><path d="m7 15 4-4 3 2 5-7" /></>,
  user: <><circle cx="12" cy="8" r="4" /><path d="M4 21c.4-4.1 3-6 8-6s7.6 1.9 8 6" /></>,
  close: <path d="M5 5 19 19M19 5 5 19" />,
  check: <path d="m5 12 4 4L19 6" />,
  trash: <><path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7" /></>,
};

export function Icon({ name, size = 20, ...props }: SVGProps<SVGSVGElement> & { name: IconName; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>{paths[name]}</svg>;
}
