import type React from 'react';

type OctopusMascotProps = {
  className?: string;
  title?: string;
};

/**
 * Smart Octopus mascot — an ink-wash cephalopod for hero / login / empty / 404 art.
 * Coral body (the one place coral lives, kept clear of the red/green price palette),
 * gold suction-cups, ink tentacles drifting over a market trend line. Themed via
 * CSS variables so it sits naturally in both light and dark.
 */
export const OctopusMascot: React.FC<OctopusMascotProps> = ({ className, title = 'Smart Octopus' }) => (
  <svg
    viewBox="0 0 240 220"
    className={className}
    role="img"
    aria-label={title}
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
  >
    <title>{title}</title>
    <defs>
      <radialGradient id="octo-body" cx="42%" cy="34%" r="72%">
        <stop offset="0%" stopColor="hsl(8 88% 72%)" />
        <stop offset="55%" stopColor="hsl(8 78% 63%)" />
        <stop offset="100%" stopColor="hsl(6 64% 50%)" />
      </radialGradient>
      <linearGradient id="octo-ink" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor="hsl(8 70% 60%)" />
        <stop offset="100%" stopColor="hsl(220 40% 32%)" />
      </linearGradient>
    </defs>

    {/* deep-sea ink halo */}
    <ellipse cx="120" cy="118" rx="96" ry="92" fill="hsl(var(--primary) / 0.07)" />

    {/* market trend the octopus reaches across */}
    <path
      d="M26 168 L74 138 L104 152 L150 110 L214 60"
      stroke="hsl(var(--primary))"
      strokeWidth="2.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      opacity="0.5"
    />
    <circle cx="214" cy="60" r="4.5" fill="hsl(var(--primary))" />

    {/* eight drifting tentacles */}
    <g stroke="url(#octo-ink)" strokeWidth="9" strokeLinecap="round" fill="none" opacity="0.92">
      <path d="M92 132 C 70 158, 58 176, 40 182" />
      <path d="M104 140 C 92 170, 86 190, 74 202" />
      <path d="M118 143 C 114 174, 116 194, 112 208" />
      <path d="M132 140 C 144 168, 152 188, 150 204" />
      <path d="M144 132 C 166 156, 182 172, 196 178" />
      <path d="M150 120 C 178 132, 198 140, 214 136" />
    </g>
    {/* gold suction cups */}
    <g fill="hsl(var(--primary))" opacity="0.85">
      <circle cx="52" cy="178" r="3.4" /><circle cx="80" cy="196" r="3.4" />
      <circle cx="113" cy="203" r="3.4" /><circle cx="148" cy="198" r="3.4" />
      <circle cx="188" cy="174" r="3.4" /><circle cx="206" cy="137" r="3.4" />
    </g>

    {/* mantle / head */}
    <path
      d="M120 36c-34 0-57 23-57 54 0 20 11 34 27 41-2 9-8 16-16 20 12 3 23-1 31-8 5 1 10 2 15 2s10-1 15-2c8 7 19 11 31 8-8-4-14-11-16-20 16-7 27-21 27-41 0-31-23-54-57-54Z"
      fill="url(#octo-body)"
    />
    {/* head sheen */}
    <ellipse cx="100" cy="68" rx="20" ry="14" fill="hsl(0 0% 100% / 0.18)" />

    {/* eyes */}
    <circle cx="100" cy="92" r="11" fill="hsl(45 50% 98%)" />
    <circle cx="140" cy="92" r="11" fill="hsl(45 50% 98%)" />
    <circle cx="103" cy="94" r="5.4" fill="hsl(220 45% 12%)" />
    <circle cx="143" cy="94" r="5.4" fill="hsl(220 45% 12%)" />
    <circle cx="105" cy="91.5" r="1.8" fill="hsl(var(--primary))" />
    <circle cx="145" cy="91.5" r="1.8" fill="hsl(var(--primary))" />
    {/* calm smart brow */}
    <path d="M88 78 q12 -7 24 -1" stroke="hsl(6 60% 44%)" strokeWidth="3" strokeLinecap="round" fill="none" opacity="0.7" />
    <path d="M130 77 q12 -6 24 1" stroke="hsl(6 60% 44%)" strokeWidth="3" strokeLinecap="round" fill="none" opacity="0.7" />
  </svg>
);
