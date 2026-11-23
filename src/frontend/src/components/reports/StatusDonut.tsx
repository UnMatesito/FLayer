'use client';

import { useMemo } from 'react';
import { useTheme } from '@mui/material';
import { ResponsivePie } from '@nivo/pie';
import {
  currencySymbol,
  type Currency,
  type ReportsStatusBreakdown,
} from '@/app/api';
import { statusColor, statusLabel, DELIVERED_COLOR, OrderStatuses } from '@/utils/order';
import { buildNivoTheme } from './nivoTheme';

interface StatusDonutProps {
  data: ReportsStatusBreakdown[];
  currency: Currency;
}

type StatusDatum = {
  id: string;
  label: string;
  value: number;
  revenue: number;
  status: string;
};

export default function StatusDonut({ data, currency }: StatusDonutProps) {
  const theme = useTheme();
  const nivoTheme = useMemo(() => buildNivoTheme(theme), [theme]);
  const palette = theme.vars?.palette ?? theme.palette;

  const colorFor = (status: string) => {
    if (status === OrderStatuses.DELIVERED) return DELIVERED_COLOR;
    const color = statusColor(status);
    if (color === 'default') return palette.slate;
    return palette[color].main;
  };

  const chartData: StatusDatum[] = data.map((item) => ({
    id: statusLabel(item.status),
    label: statusLabel(item.status),
    value: item.orders,
    revenue: item.revenue,
    status: item.status,
  }));

  if (data.length === 0) {
    return <p className="text-[0.88rem] text-slate">Sin pedidos en este rango.</p>;
  }

  return (
    <div className="grid grid-cols-1 items-center gap-2 sm:grid-cols-[minmax(0,220px)_1fr]">
      <div
        className="h-[200px] w-full"
        data-testid="status-donut"
        aria-label="Pedidos por estado"
      >
        <ResponsivePie
          data={chartData}
          margin={{ top: 8, right: 8, bottom: 8, left: 8 }}
          innerRadius={0.62}
          padAngle={2}
          cornerRadius={3}
          activeOuterRadiusOffset={6}
          colors={({ data: datum }) => colorFor(datum.status)}
          borderWidth={0}
          enableArcLabels={false}
          enableArcLinkLabels={false}
          valueFormat={(value) => `${value} pedidos`}
          theme={nivoTheme}
          role="img"
          animate={false}
          tooltip={({ datum }) => (
            <div className="flex flex-col gap-0.5">
              <span className="font-semibold">{datum.label}</span>
              <span>{datum.value} pedidos</span>
              <span>
                {currencySymbol(currency)}
                {datum.data.revenue.toLocaleString('es-AR', {
                  maximumFractionDigits: 0,
                })}
              </span>
            </div>
          )}
        />
      </div>

      <div>
        {data.map((item) => (
          <div
            key={item.status}
            className="flex items-center justify-between gap-2 border-b border-line py-1.5 last:border-b-0"
          >
            <span className="flex min-w-0 items-center gap-2">
              <span
                aria-hidden
                className="inline-block size-2.5 shrink-0 rounded-full"
                style={{ backgroundColor: colorFor(item.status) }}
              />
              <span className="truncate text-[0.88rem]">{statusLabel(item.status)}</span>
            </span>
            <span className="flex shrink-0 items-center gap-2 font-mono text-[0.78rem] text-slate">
              <span>{item.orders}</span>
              <span className="text-ink">
                {currencySymbol(currency)}
                {item.revenue.toLocaleString('es-AR', { maximumFractionDigits: 0 })}
              </span>
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
