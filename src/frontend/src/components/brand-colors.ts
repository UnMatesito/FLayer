import { ColorService } from 'react-color-palette';

export const HEX_PATTERN = /^#[0-9a-fA-F]{6}$/;

export function normalizeHex(raw: string): string | null {
  const value = raw.trim();
  if (!HEX_PATTERN.test(value)) return null;
  return `#${value.slice(1).toUpperCase()}`;
}

export function toHsl(
  hex: string,
  hueShift: number,
  saturationFloor: number,
  lightness: number,
): string {
  const { h, s, v } = toHsv(hex);
  const hue = (((h + hueShift) % 360) + 360) % 360;
  const saturation = clamp(s, saturationFloor * 100, 100);
  const light = clamp(lightness + (v / 100) * 0.18, 0.1, 0.92);
  return `hsl(${hue.toFixed(0)} ${saturation.toFixed(0)}% ${(light * 100).toFixed(0)}%)`;
}

export interface BrandAtmosphere {
  '--brand': string;
  '--brand-1': string;
  '--brand-2': string;
  '--brand-3': string;
  /** Brand-colored type, already checked for legibility against the aurora of each
   *  scheme. Brand text has to follow the live pick, not the app theme, and a fixed
   *  lightness cannot do that: cyan at 30% is still too bright on a light aurora. */
  '--brand-ink-light': string;
  '--brand-ink-dark': string;
}

/** Worst-case backdrops for brand-colored type. In the light scheme that is the
 *  near-white aurora; in the dark scheme it is the *card* paper, because the brand
 *  eyebrows and numerals also sit on cards, and card paper is lighter than the
 *  aurora. Targeting the lighter dark surface covers both. */
const LIGHT_BACKDROP = '#FFFFFF';
const DARK_BACKDROP = '#23272E';
/** Above the 4.5:1 AA floor on purpose: the real backdrop is a moving gradient, so
 *  the ink needs headroom rather than landing exactly on the line. */
const MIN_CONTRAST = 5.5;

/** `ColorService.toHsv` is typed as taking a string but actually expects an IColor —
 *  hand it a hex and it answers with junk (h 66, s 2, v 0 for `#E66B2E`). `convert`
 *  is the way in. Its `s` and `v` channels are 0–100, not 0–1, and it has no `hsl`
 *  model at all — asking for one silently returns black. */
function toHsv(hex: string): { h: number; s: number; v: number } {
  return ColorService.convert('hex', hex).hsv;
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

/** WCAG relative luminance from 0-255 sRGB channels. */
function luminance(rgb: { r: number; g: number; b: number }): number {
  const [r, g, b] = [rgb.r, rgb.g, rgb.b].map((channel) => {
    const v = channel / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: number, b: number): number {
  const [high, low] = a > b ? [a, b] : [b, a];
  return (high + 0.05) / (low + 0.05);
}

/** Walks the picked hue toward black or white until it clears MIN_CONTRAST on the
 *  given backdrop. Saturation is only given up once brightness runs out, which is
 *  what deep blues need to get light enough for the dark aurora. */
function legibleInk(
  h: number,
  s: number,
  backdrop: string,
  toward: 'black' | 'white',
): string {
  const bg = luminance(ColorService.convert('hex', backdrop).rgb);
  const saturations =
    toward === 'white' ? [s, s * 0.7, s * 0.45, s * 0.25, 0] : [s, clamp(s + 20, 0, 100), 100];
  const values = toward === 'white' ? [96, 92, 88, 82, 76, 68, 60, 52] : [40, 34, 28, 22, 16, 10, 6];

  for (const saturation of saturations) {
    for (const v of values) {
      const candidate = ColorService.convert('hsv', { h, s: saturation, v, a: 1 });
      if (contrast(luminance(candidate.rgb), bg) >= MIN_CONTRAST) return candidate.hex;
    }
  }
  return toward === 'white' ? '#FFFFFF' : '#000000';
}

/** Derives the whole background atmosphere from a single brand color, so the page
 *  reads as one system instead of a rainbow of unrelated blobs. */
export function brandAtmosphere(hex: string): BrandAtmosphere {
  const base = HEX_PATTERN.test(hex) ? hex.toUpperCase() : '#E66B2E';
  const { h, s } = toHsv(base);
  // A floor keeps a near-gray pick from turning brand-colored text into body text,
  // which is the whole reason to color it in the first place.
  const saturation = clamp(s, 45, 100);
  return {
    '--brand': base,
    '--brand-1': toHsl(base, 26, 0.62, 0.6),
    '--brand-2': toHsl(base, -38, 0.55, 0.48),
    '--brand-3': toHsl(base, 104, 0.42, 0.64),
    '--brand-ink-light': legibleInk(h, saturation, LIGHT_BACKDROP, 'black'),
    '--brand-ink-dark': legibleInk(h, saturation, DARK_BACKDROP, 'white'),
  };
}
