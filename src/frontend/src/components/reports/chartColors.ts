import { luminance } from '@/app/theme';

export const FILAMENT_COLORS: string[] = [
  '#2563EB', // Blue
  '#059669', // Emerald
  '#D97706', // Amber
  '#7C3AED', // Violet
  '#DC2626', // Red
  '#0891B2', // Cyan
  '#EA580C', // Orange
  '#4F46E5', // Indigo
  '#16A34A', // Green
  '#DB2777', // Pink
  '#0284C7', // Sky Blue
  '#CA8A04', // Yellow Gold
  '#9333EA', // Purple
  '#0D9488', // Teal
  '#E11D48', // Rose
  '#65A30D', // Lime
  '#6366F1', // Iris
  '#B45309', // Warm Ochre
  '#C026D3', // Fuchsia
  '#10B981', // Mint
  '#BE123C', // Crimson
  '#4338CA', // Deep Indigo
  '#047857', // Forest
  '#C2410C', // Rust
];

function channels(hex: string): [number, number, number] {
  if (!hex || typeof hex !== 'string') return [255, 132, 0];
  const value = hex.replace('#', '').trim();
  const normalized =
    value.length === 3
      ? value
          .split('')
          .map((char) => char + char)
          .join('')
      : value;
  const number = Number.parseInt(normalized, 16);
  if (Number.isNaN(number) || normalized.length !== 6) {
    return [255, 132, 0];
  }
  return [(number >> 16) & 255, (number >> 8) & 255, number & 255];
}

export function mixHex(base: string, target: string, amount: number): string {
  const [r1, g1, b1] = channels(base);
  const [r2, g2, b2] = channels(target);
  const blend = (a: number, b: number) => Math.round(a + (b - a) * amount);
  return `#${[blend(r1, r2), blend(g1, g2), blend(b1, b2)]
    .map((value) => value.toString(16).padStart(2, '0'))
    .join('')}`;
}

export function readableText(hex: string, light = '#111827', dark = '#FFFFFF'): string {
  try {
    return luminance(hex) > 0.45 ? light : dark;
  } catch {
    return dark;
  }
}
