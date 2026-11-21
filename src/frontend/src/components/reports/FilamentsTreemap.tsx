'use client';

import { useMemo } from 'react';
import { useTheme } from '@mui/material';
import { ResponsiveTreeMap, type NodeProps } from '@nivo/treemap';
import type { ReportsFilamentConsumption } from '@/app/api';
import { luminance } from '@/app/theme';
import { FilamentIcon } from '@/components/FilamentIcon';
import { FILAMENT_COLORS, readableText } from './chartColors';
import { buildNivoTheme } from './nivoTheme';

interface FilamentsTreemapProps {
  data: ReportsFilamentConsumption[];
  maxItems?: number;
}

interface FilamentTreeNode {
  id: string;
  name: string;
  material?: string;
  brand?: string;
  colorName?: string | null;
  grams: number;
  movements: number;
  color: string;
  children?: FilamentTreeNode[];
}

function labelFor(item: ReportsFilamentConsumption): string {
  const parts: string[] = [];
  if (item.filament_type) parts.push(item.filament_type);
  if (item.brand) parts.push(item.brand);
  if (item.color_name) parts.push(item.color_name);
  return parts.length > 0 ? parts.join(' · ') : 'Filamento';
}

function formatGrams(value: number): string {
  return `${value.toLocaleString('es-AR', { maximumFractionDigits: 2 })} g`;
}

function isValidHex(hex?: string | null): hex is string {
  if (!hex || typeof hex !== 'string') return false;
  const clean = hex.replace('#', '').trim();
  return (clean.length === 3 || clean.length === 6) && /^[0-9a-fA-F]+$/.test(clean);
}

function TreemapNode({ node, borderWidth = 1 }: NodeProps<FilamentTreeNode>) {
  const item = node.data;
  const { width, height } = node;

  if (width <= 0 || height <= 0) return null;

  const isLightBg = luminance(item.color) > 0.45;
  const textColor = isLightBg ? '#111827' : '#FFFFFF';
  const subtextColor = isLightBg ? 'rgba(17, 24, 39, 0.78)' : 'rgba(255, 255, 255, 0.85)';
  const textShadow = isLightBg
    ? '0 1px 1px rgba(255, 255, 255, 0.6)'
    : '0 1px 2px rgba(0, 0, 0, 0.65)';

  const padX = width < 70 ? 4 : 8;
  const padY = height < 50 ? 4 : 8;

  const canShowMaterial = height >= 20 && width >= 32;
  const canShowBrand = height >= 38 && width >= 48 && item.brand !== '—';
  const canShowColor = height >= 54 && width >= 56 && item.colorName !== '—';
  const canShowGrams = height >= 72 && width >= 64;

  const maxChars = Math.max(Math.floor((width - padX * 2) / 7), 3);
  const truncate = (str: string, len: number) =>
    str.length > len ? `${str.slice(0, Math.max(len - 1, 1))}…` : str;

  return (
    <g
      transform={`translate(${node.x},${node.y})`}
      onMouseEnter={node.onMouseEnter}
      onMouseMove={node.onMouseMove}
      onMouseLeave={node.onMouseLeave}
      onClick={node.onClick}
      style={{ cursor: 'pointer' }}
    >
      <rect
        data-testid={`node.${node.id}`}
        width={width}
        height={height}
        fill={node.color}
        stroke={node.borderColor}
        strokeWidth={borderWidth}
        rx={3}
        ry={3}
      />
      {canShowMaterial && (
        <text
          x={padX}
          y={padY + 11}
          style={{
            fill: textColor,
            fontFamily: "var(--font-sans, 'Overpass', sans-serif)",
            textShadow,
            pointerEvents: 'none',
            userSelect: 'none',
          }}
        >
          <tspan
            x={padX}
            dy={0}
            fontSize={width < 70 ? 11 : 12}
            fontWeight={700}
            letterSpacing="-0.01em"
          >
            {truncate(item.material || 'Filamento', maxChars)}
          </tspan>

          {canShowBrand && (
            <tspan
              x={padX}
              dy={14}
              fontSize={10}
              fontWeight={500}
              fill={subtextColor}
            >
              {truncate(item.brand || '', maxChars)}
            </tspan>
          )}

          {canShowColor && (
            <tspan
              x={padX}
              dy={13}
              fontSize={9.5}
              fontWeight={400}
              fill={subtextColor}
            >
              {truncate(item.colorName || '', maxChars)}
            </tspan>
          )}

          {canShowGrams && (
            <tspan
              x={padX}
              dy={14}
              fontSize={9.5}
              fontWeight={600}
              fontFamily="var(--font-mono, monospace)"
              fill={textColor}
            >
              {formatGrams(item.grams)}
            </tspan>
          )}
        </text>
      )}
    </g>
  );
}

export default function FilamentsTreemap({ data, maxItems = 30 }: FilamentsTreemapProps) {
  const theme = useTheme();
  const nivoTheme = useMemo(() => buildNivoTheme(theme), [theme]);
  const palette = theme.vars?.palette ?? theme.palette;

  // Filter out non-positive entries and take up to maxItems (default 30)
  const chartItems = useMemo(
    () => data.filter((item) => item.grams > 0).slice(0, maxItems),
    [data, maxItems],
  );

  const treeData = useMemo(
    () => ({
      name: 'Filamentos',
      grams: 0,
      movements: 0,
      id: 'root',
      color: '#000000',
      children: chartItems.map<FilamentTreeNode>((item, index) => {
        // Represent the filament in its registered color; fallback to distinct palette if unassigned
        const assignedColor = isValidHex(item.color_hex)
          ? item.color_hex
          : FILAMENT_COLORS[index % FILAMENT_COLORS.length];

        return {
          id: `${item.filament_type}-${item.brand}-${item.color_name ?? ''}-${index}`,
          name: labelFor(item),
          material: item.filament_type || 'Filamento',
          brand: item.brand || '—',
          colorName: item.color_name || '—',
          grams: item.grams,
          movements: item.movements,
          color: assignedColor,
        };
      }),
    }),
    [chartItems],
  );

  if (data.length === 0 || chartItems.length === 0) {
    return <p className="text-[0.88rem] text-slate">Sin consumo en este rango.</p>;
  }

  return (
    <div
      className="h-[300px] w-full sm:h-[380px]"
      data-testid="filaments-chart"
      aria-label="Consumo de filamento por filamento"
    >
      <ResponsiveTreeMap<FilamentTreeNode>
        data={treeData}
        identity="id"
        value="grams"
        leavesOnly
        tile="squarify"
        margin={{ top: 2, right: 2, bottom: 2, left: 2 }}
        innerPadding={3}
        outerPadding={3}
        enableLabel={false}
        nodeComponent={TreemapNode}
        valueFormat={formatGrams}
        colors={(node) => (node.data as FilamentTreeNode).color}
        borderWidth={1}
        borderColor={palette.line}
        nodeOpacity={1}
        enableParentLabel={false}
        theme={nivoTheme}
        animate={false}
        role="img"
        ariaLabel="Consumo de filamento por filamento"
        tooltip={({ node }) => {
          const item = node.data as FilamentTreeNode;
          return (
            <div className="min-w-[150px] rounded-md border border-line bg-snow px-2.5 py-1.5 font-mono text-[0.75rem] text-ink shadow-lg">
              <div className="flex items-center gap-1.5 font-semibold">
                <span className="shrink-0 flex items-center">
                  <FilamentIcon
                    color={item.color}
                    size={16}
                    hole="var(--mui-palette-background-paper, #FFFFFF)"
                  />
                </span>
                <span className="truncate">{item.name}</span>
              </div>
              <div className="mt-1 text-slate">
                {formatGrams(node.value)}
                <span className="ml-1.5">· {item.movements} mov.</span>
              </div>
            </div>
          );
        }}
      />
    </div>
  );
}
