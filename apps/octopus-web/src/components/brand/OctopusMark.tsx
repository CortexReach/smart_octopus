import type React from 'react';

type OctopusMarkProps = {
  className?: string;
  title?: string;
};

/**
 * Smart Octopus / 聪明的章鱼 — brand mark.
 * Geometric ink-octopus: a domed mantle reading as an upward candlestick,
 * eight tentacles fanning out across "every market". Uses currentColor for
 * the ink body and a gold accent so it adapts to both themes.
 */
export const OctopusMark: React.FC<OctopusMarkProps> = ({ className, title = 'Smart Octopus' }) => (
  <svg
    viewBox="0 0 32 32"
    className={className}
    role="img"
    aria-label={title}
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
  >
    <title>{title}</title>
    {/* rising trend the mantle sits on */}
    <path
      d="M4 22.5 L11 17 L16 20 L28 9.5"
      stroke="hsl(var(--primary))"
      strokeWidth="1.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      opacity="0.55"
    />
    {/* mantle / head */}
    <path
      d="M16 3.2c-5.1 0-8.7 3.4-8.7 8 0 3 1.6 5.1 4 6.2-.3 1.4-1.2 2.4-2.3 3 1.7.4 3.3-.1 4.5-1.1.8.2 1.6.3 2.5.3s1.7-.1 2.5-.3c1.2 1 2.8 1.5 4.5 1.1-1.1-.6-2-1.6-2.3-3 2.4-1.1 4-3.2 4-6.2 0-4.6-3.6-8-8.7-8Z"
      fill="currentColor"
    />
    {/* eyes */}
    <circle cx="12.7" cy="11.4" r="1.5" fill="hsl(var(--background))" />
    <circle cx="19.3" cy="11.4" r="1.5" fill="hsl(var(--background))" />
    <circle cx="13.1" cy="11.7" r="0.7" fill="hsl(var(--primary))" />
    <circle cx="19.7" cy="11.7" r="0.7" fill="hsl(var(--primary))" />
    {/* eight tentacles */}
    <g stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" fill="none">
      <path d="M9.5 18.5c-1.6 1.8-3 2.6-4.8 2.9" />
      <path d="M11.4 19.4c-1 2.2-2 3.4-3.6 4.2" />
      <path d="M13.6 19.9c-.5 2.4-.9 3.9-2 5.2" />
      <path d="M16 20.1c.1 2.6.1 4.3-.4 5.9" opacity="0.9" />
      <path d="M18.4 19.9c.5 2.4.9 3.9 2 5.2" />
      <path d="M20.6 19.4c1 2.2 2 3.4 3.6 4.2" />
      <path d="M22.5 18.5c1.6 1.8 3 2.6 4.8 2.9" />
      <path d="M16 20.1c-.1 2.6-.1 4.3.4 5.9" opacity="0.4" />
    </g>
  </svg>
);
