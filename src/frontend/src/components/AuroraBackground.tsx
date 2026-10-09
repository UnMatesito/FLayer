'use client';

import type { CSSProperties } from 'react';
import { brandAtmosphere } from './brand-colors';

interface AuroraBackgroundProps {
  color: string;
}

/** Decorative atmosphere layer: a slow molten field built from the maker's chosen
 *  brand color, so picking a color on this screen visibly re-tints the page.
 *  Purely presentational — all motion is CSS and respects reduced-motion. */
export default function AuroraBackground({ color }: AuroraBackgroundProps) {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 -z-10 w-full overflow-hidden" style={brandAtmosphere(color) as CSSProperties}>
      <div className="aurora-wash" />
      <div className="aurora-blobs">
        <div className="aurora-blob aurora-blob-a" />
        <div className="aurora-blob aurora-blob-b" />
        <div className="aurora-blob aurora-blob-c" />
        <div className="aurora-blob aurora-blob-d" />
      </div>
      <div className="aurora-grid" />
      <div className="aurora-calm" />
    </div>
  );
}
