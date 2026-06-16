import { useId } from 'react';

/**
 * FantasyCube's shared blue-and-white cube mark.
 *
 * The same component is used by the cover and the application shell so the
 * product no longer ships with two visually different logos.  The SVG remains
 * crisp at favicon, sidebar and cover sizes without depending on raster assets.
 */
export default function BrandLogo({ size = 42, className = '', animated = false }) {
  const rawId = useId();
  const gradientId = `fc-cube-${rawId.replace(/[^a-zA-Z0-9_-]/g, '')}`;

  return (
    <span
      className={`brand-logo ${animated ? 'is-animated' : ''} ${className}`.trim()}
      style={{ '--brand-logo-size': `${size}px` }}
      aria-hidden="true"
    >
      <svg viewBox="0 0 64 64" fill="none" focusable="false">
        <defs>
          <linearGradient id={gradientId} x1="31" y1="26" x2="53" y2="55" gradientUnits="userSpaceOnUse">
            <stop stopColor="#79B7FF" />
            <stop offset="0.48" stopColor="#438DF4" />
            <stop offset="1" stopColor="#1E67E8" />
          </linearGradient>
        </defs>
        <path
          d="M32 8 54 20.8 32 33.6 10 20.8 32 8Z"
          fill="#FFFFFF"
          stroke="#4B91F4"
          strokeWidth="4.4"
          strokeLinejoin="round"
        />
        <path
          d="M10 20.8 32 33.6V57L10 44.2V20.8Z"
          fill="#FFFFFF"
          stroke="#4B91F4"
          strokeWidth="4.4"
          strokeLinejoin="round"
        />
        <path
          d="M54 20.8 32 33.6V57l22-12.8V20.8Z"
          fill={`url(#${gradientId})`}
          stroke="#2D79ED"
          strokeWidth="4.4"
          strokeLinejoin="round"
        />
        <path d="M32 33.6V57" stroke="#2D79ED" strokeWidth="3.1" strokeLinecap="round" />
      </svg>
    </span>
  );
}
