import type { ReactNode } from "react";

/** Small inline icons (20×20, currentColor). All are decorative: aria-hidden. */

type IconProps = { className?: string };

function Svg({ className = "h-4 w-4", children }: IconProps & { children: ReactNode }) {
  return (
    <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true" className={className}>
      {children}
    </svg>
  );
}

export function PinIcon(props: IconProps) {
  return (
    <Svg {...props}>
      <path
        fillRule="evenodd"
        d="M9.69 18.93a.75.75 0 0 0 .62 0l.03-.01.07-.04a10.6 10.6 0 0 0 1.1-.69 15.5 15.5 0 0 0 2.42-2.13C15.5 14.38 17 12.04 17 9A7 7 0 1 0 3 9c0 3.04 1.5 5.38 3.07 7.06a15.5 15.5 0 0 0 3.52 2.82l.07.04.03.01ZM10 11.25a2.25 2.25 0 1 0 0-4.5 2.25 2.25 0 0 0 0 4.5Z"
        clipRule="evenodd"
      />
    </Svg>
  );
}

export function CrosshairIcon(props: IconProps) {
  return (
    <Svg {...props}>
      <path
        fillRule="evenodd"
        d="M10 1a.75.75 0 0 1 .75.75v1.3a7 7 0 0 1 6.2 6.2h1.3a.75.75 0 0 1 0 1.5h-1.3a7 7 0 0 1-6.2 6.2v1.3a.75.75 0 0 1-1.5 0v-1.3a7 7 0 0 1-6.2-6.2h-1.3a.75.75 0 0 1 0-1.5h1.3a7 7 0 0 1 6.2-6.2v-1.3A.75.75 0 0 1 10 1Zm0 3.5a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11ZM10 8a2 2 0 1 1 0 4 2 2 0 0 1 0-4Z"
        clipRule="evenodd"
      />
    </Svg>
  );
}

export function CalendarIcon(props: IconProps) {
  return (
    <Svg {...props}>
      <path
        fillRule="evenodd"
        d="M5.75 2a.75.75 0 0 1 .75.75V4h7V2.75a.75.75 0 0 1 1.5 0V4h.25A2.75 2.75 0 0 1 18 6.75v8.5A2.75 2.75 0 0 1 15.25 18H4.75A2.75 2.75 0 0 1 2 15.25v-8.5A2.75 2.75 0 0 1 4.75 4H5V2.75A.75.75 0 0 1 5.75 2Zm-1 5.5c-.69 0-1.25.56-1.25 1.25v6.5c0 .69.56 1.25 1.25 1.25h10.5c.69 0 1.25-.56 1.25-1.25v-6.5c0-.69-.56-1.25-1.25-1.25H4.75Z"
        clipRule="evenodd"
      />
    </Svg>
  );
}

export function WalkIcon(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M11.5 4.25a1.75 1.75 0 1 0 0-3.5 1.75 1.75 0 0 0 0 3.5ZM9.1 5.6a1.5 1.5 0 0 1 1.66-.1l2.1 1.22c.25.15.43.39.5.67l.47 1.9 1.8.9a.75.75 0 1 1-.67 1.34l-2.1-1.05a.75.75 0 0 1-.39-.5l-.24-.97-.86 3.03 2.1 2.1c.12.12.2.27.23.44l.5 3a.75.75 0 1 1-1.48.24l-.46-2.76-1.83-1.83-1.12 2.62a.75.75 0 0 1-.36.38l-3 1.5a.75.75 0 0 1-.67-1.34l2.75-1.38 2.04-7.13-.75-.43-1.8 1.36v1.89a.75.75 0 0 1-1.5 0V8.5c0-.24.11-.46.3-.6L9.1 5.6Z" />
    </Svg>
  );
}

export function SparkleIcon(props: IconProps) {
  return (
    <Svg {...props}>
      <path d="M10 1.5a.75.75 0 0 1 .72.54l1.07 3.67a3 3 0 0 0 2.02 2.02l3.67 1.07a.75.75 0 0 1 0 1.44l-3.67 1.07a3 3 0 0 0-2.02 2.02l-1.07 3.67a.75.75 0 0 1-1.44 0l-1.07-3.67a3 3 0 0 0-2.02-2.02l-3.67-1.07a.75.75 0 0 1 0-1.44l3.67-1.07a3 3 0 0 0 2.02-2.02l1.07-3.67A.75.75 0 0 1 10 1.5Z" />
    </Svg>
  );
}

export function CheckBadgeIcon(props: IconProps) {
  return (
    <Svg {...props}>
      <path
        fillRule="evenodd"
        d="M16.4 4.7a.75.75 0 0 1 .1 1.05l-7.5 9a.75.75 0 0 1-1.1.05l-4-4a.75.75 0 1 1 1.06-1.06l3.42 3.42 6.97-8.36a.75.75 0 0 1 1.05-.1Z"
        clipRule="evenodd"
      />
    </Svg>
  );
}

/** A friendly emoji for a destination category, shown next to its name. */
export function categoryEmoji(category: string): string {
  const c = category.toLowerCase();
  if (/(dining|food|restaurant|cafe|coffee|fast_food|pizza|snack)/.test(c)) return "🍽️";
  if (/(library|study)/.test(c)) return "📚";
  if (/(gym|recreation|sport|fitness|park)/.test(c)) return "🏃";
  if (/(bank|atm)/.test(c)) return "🏦";
  if (/(pharmacy|clinic|health|hospital)/.test(c)) return "💊";
  if (/(post)/.test(c)) return "📮";
  if (/(grocery|market|shop|store|supermarket|convenience)/.test(c)) return "🛒";
  if (/(residence|dorm|housing|hall)/.test(c)) return "🏠";
  if (/(parking)/.test(c)) return "🅿️";
  return "📍";
}
