import type { SVGProps } from "react";

type P = SVGProps<SVGSVGElement> & { size?: number };
const base = (size = 18) => ({
  width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor",
  strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const,
});

export const Shield = ({ size = 34, ...p }: P) => (
  <svg width={size} height={size} viewBox="0 0 40 40" {...p}>
    <defs>
      <linearGradient id="kg" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stopColor="#2A3A85" />
        <stop offset="1" stopColor="#4A66D6" />
      </linearGradient>
    </defs>
    <path d="M20 3 6 8.5v9.2c0 8.8 6 15.8 14 17.8 8-2 14-9 14-17.8V8.5L20 3z" fill="url(#kg)" stroke="#D08A4E" strokeWidth="1.6" />
    <path d="M20 7.4 10 11.3v6.5c0 6.5 4.3 11.6 10 13.2V7.4z" fill="#fff" opacity=".16" />
    <path d="m13.5 19.5 4.5 4.5 8.5-9" stroke="#35C9BE" strokeWidth="2.8" fill="none" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

export const Grid = (p: P) => (<svg {...base(p.size)} {...p}><rect x="3" y="3" width="7" height="9" rx="1.5" /><rect x="14" y="3" width="7" height="5" rx="1.5" /><rect x="14" y="12" width="7" height="9" rx="1.5" /><rect x="3" y="16" width="7" height="5" rx="1.5" /></svg>);
export const Pulse = (p: P) => (<svg {...base(p.size)} {...p}><path d="M3 12h4l3-8 4 16 3-8h4" /></svg>);
export const Check = (p: P) => (<svg {...base(p.size)} {...p}><path d="m5 12 5 5L20 7" /></svg>);
export const Hand = (p: P) => (<svg {...base(p.size)} {...p}><path d="M9 11V5a1.5 1.5 0 0 1 3 0v6m0-1V4a1.5 1.5 0 0 1 3 0v7m0-4a1.5 1.5 0 0 1 3 0v7a7 7 0 0 1-7 7h-.6a6 6 0 0 1-4.6-2.2L4 15.5a1.6 1.6 0 0 1 2.4-2.1L9 16" /></svg>);
export const Siren = (p: P) => (<svg {...base(p.size)} {...p}><path d="M7 18v-6a5 5 0 0 1 10 0v6" /><path d="M5 21h14M12 3v2M4.2 6.2l1.4 1.4M19.8 6.2l-1.4 1.4" /><rect x="5" y="18" width="14" height="3" rx="1" /></svg>);
export const Scroll = (p: P) => (<svg {...base(p.size)} {...p}><path d="M8 21h10a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v14a2 2 0 0 1-2 2h4z" /><path d="M10 8h6M10 12h6M10 16h4" /></svg>);
export const Key = (p: P) => (<svg {...base(p.size)} {...p}><circle cx="8" cy="15" r="4" /><path d="m10.8 12.2 8.2-8.2M17 6l2 2M14.5 8.5l2 2" /></svg>);
export const Sun = (p: P) => (<svg {...base(p.size)} {...p}><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>);
export const Moon = (p: P) => (<svg {...base(p.size)} {...p}><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" /></svg>);
export const Logout = (p: P) => (<svg {...base(p.size)} {...p}><path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l-5-5 5-5M5 12h11" /></svg>);
export const Menu = (p: P) => (<svg {...base(p.size)} {...p}><path d="M4 6h16M4 12h16M4 18h16" /></svg>);
export const X = (p: P) => (<svg {...base(p.size)} {...p}><path d="M6 6l12 12M18 6 6 18" /></svg>);
export const Play = (p: P) => (<svg {...base(p.size)} {...p}><path d="M7 5v14l11-7z" /></svg>);
export const Pause = (p: P) => (<svg {...base(p.size)} {...p}><path d="M8 5v14M16 5v14" /></svg>);
export const Download = (p: P) => (<svg {...base(p.size)} {...p}><path d="M12 4v12m0 0-5-5m5 5 5-5M4 20h16" /></svg>);
export const Globe = (p: P) => (<svg {...base(p.size)} {...p}><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" /></svg>);
export const Bolt = (p: P) => (<svg {...base(p.size)} {...p}><path d="M13 2 4 14h7l-1 8 9-12h-7z" /></svg>);
export const Bot = (p: P) => (<svg {...base(p.size)} {...p}><rect x="4" y="8" width="16" height="12" rx="3" /><path d="M12 4v4M9 13h.01M15 13h.01M9 17h6" /></svg>);
export const User = (p: P) => (<svg {...base(p.size)} {...p}><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></svg>);
export const Clock = (p: P) => (<svg {...base(p.size)} {...p}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>);
export const Arrow = (p: P) => (<svg {...base(p.size)} {...p}><path d="M5 12h14m-5-5 5 5-5 5" /></svg>);
export const Info = (p: P) => (<svg {...base(p.size)} {...p}><circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.01" /></svg>);
export const Inbox = (p: P) => (<svg {...base(p.size)} {...p}><path d="M3 13h5l2 3h4l2-3h5M5 5h14l2 8v6H3v-6z" /></svg>);
export const Refresh = (p: P) => (<svg {...base(p.size)} {...p}><path d="M20 11a8 8 0 0 0-14.3-4.9L4 8M4 4v4h4M4 13a8 8 0 0 0 14.3 4.9L20 16m0 4v-4h-4" /></svg>);
export const Radar = (p: P) => (<svg {...base(p.size)} {...p}><circle cx="12" cy="12" r="9" /><circle cx="12" cy="12" r="5" /><path d="M12 12 18.5 5.5" /><circle cx="15.5" cy="9" r="1" fill="currentColor" /></svg>);
export const Lock = (p: P) => (<svg {...base(p.size)} {...p}><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>);
export const Unlock = (p: P) => (<svg {...base(p.size)} {...p}><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 7.7-1.5" /></svg>);
