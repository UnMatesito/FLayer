import type { Theme } from '@mui/material/styles';

const MONO =
  'var(--font-overpass-mono), "Overpass Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';

export function buildNivoTheme(theme: Theme) {
  const palette = theme.vars?.palette ?? theme.palette;
  return {
    background: 'transparent',
    text: {
      fill: palette.slate,
      fontSize: 11,
      fontFamily: MONO,
    },
    axis: {
      domain: {
        line: { stroke: palette.line, strokeWidth: 1 },
      },
      ticks: {
        line: { stroke: palette.line, strokeWidth: 1 },
        text: {
          fill: palette.slate,
          fontSize: 10,
          fontFamily: MONO,
        },
      },
      legend: {
        text: {
          fill: palette.ink,
          fontSize: 11,
          fontFamily: MONO,
        },
      },
    },
    grid: {
      line: {
        stroke: palette.line,
        strokeWidth: 1,
        strokeDasharray: '3 3',
      },
    },
    legends: {
      text: {
        fill: palette.slate,
        fontSize: 11,
        fontFamily: MONO,
      },
    },
    labels: {
      text: {
        fill: palette.ink,
        fontSize: 11,
        fontFamily: MONO,
      },
    },
    crosshair: {
      line: {
        stroke: palette.slate,
        strokeWidth: 1,
        strokeOpacity: 0.5,
        strokeDasharray: '4 4',
      },
    },
    tooltip: {
      container: {
        background: palette.snow,
        color: palette.ink,
        border: `1px solid ${palette.line}`,
        borderRadius: 4,
        boxShadow: '0 6px 18px rgba(0, 0, 0, 0.18)',
        fontFamily: MONO,
        fontSize: 12,
        padding: '8px 10px',
      },
    },
  };
}
