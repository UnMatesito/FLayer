import { describe, expect, it } from 'vitest';
import { brandAtmosphere, toHsl, normalizeHex } from '@/components/brand-colors';

function luminance(hex: string): number {
  const value = hex.replace('#', '');
  const channels = [0, 2, 4].map((i) => parseInt(value.slice(i, i + 2), 16) / 255);
  const [r, g, b] = channels.map((c) =>
    c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high + 0.05) / (low + 0.05);
}

/** react-color-palette's hsv2rgb, for checking the hue the atmosphere kept. */
function hueOf(hsl: string): number {
  return Number(hsl.match(/hsl\((\d+)/)?.[1]);
}

const PICKS = ['#E66B2E', '#0FA3A3', '#7C3AED', '#B91C1C', '#FACC15', '#111827', '#FFFFFF'];

describe('brandAtmosphere', () => {
  it('keeps the hue of the pick instead of drifting to another family', () => {
    // An orange pick must not produce a green wash: this regressed once because
    // `ColorService.toHsv` was called with a hex string instead of an IColor.
    const orange = brandAtmosphere('#E66B2E');
    expect(orange['--brand']).toBe('#E66B2E');
    expect(hueOf(orange['--brand-1'])).toBeGreaterThanOrEqual(20);
    expect(hueOf(orange['--brand-1'])).toBeLessThanOrEqual(60);
    expect(hueOf(orange['--brand-2'])).toBeGreaterThanOrEqual(330);
  });

  it('gives brand-colored text enough contrast on both auroras', () => {
    for (const pick of PICKS) {
      const atmosphere = brandAtmosphere(pick);
      expect(contrast(atmosphere['--brand-ink-light'], '#FFFFFF')).toBeGreaterThanOrEqual(5.5);
      // The card paper, not the aurora, is the lighter surface in the dark scheme.
      expect(contrast(atmosphere['--brand-ink-dark'], '#23272E')).toBeGreaterThanOrEqual(5.5);
    }
  });

  it('still tints the text when a near-gray pick would otherwise wash it out', () => {
    const gray = brandAtmosphere('#808080');
    expect(contrast(gray['--brand-ink-light'], '#FFFFFF')).toBeGreaterThanOrEqual(5.5);
    expect(contrast(gray['--brand-ink-dark'], '#23272E')).toBeGreaterThanOrEqual(5.5);
  });

  it('falls back to the product default for a malformed pick', () => {
    const bad = brandAtmosphere('not-a-color');
    expect(bad['--brand']).toBe('#E66B2E');
    expect(bad['--brand-ink-light']).toBe(brandAtmosphere('#E66B2E')['--brand-ink-light']);
  });
});

describe('toHsl', () => {
  it('shifts hue by a signed amount and wraps around the wheel', () => {
    expect(hueOf(toHsl('#FF0000', -38, 0.55, 0.48))).toBe(322);
    expect(hueOf(toHsl('#FF0000', 26, 0.62, 0.6))).toBe(26);
  });

  it('keeps saturation inside the 0-100 range', () => {
    const washed = toHsl('#808080', 0, 0.62, 0.6);
    const saturation = Number(washed.match(/ (\d+)%/)?.[1]);
    expect(saturation).toBe(62);
  });
});

describe('normalizeHex', () => {
  it('uppercases a valid pick and rejects anything else', () => {
    expect(normalizeHex('  #e66b2e ')).toBe('#E66B2E');
    expect(normalizeHex('#E66B2')).toBeNull();
    expect(normalizeHex('#GGGGGG')).toBeNull();
  });
});
