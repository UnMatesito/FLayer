'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTheme } from '@mui/material';
import FormControlLabel from '@mui/material/FormControlLabel';
import Switch from '@mui/material/Switch';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import { ResponsiveBar } from '@nivo/bar';
import { ResponsiveLine } from '@nivo/line';
import {
  currencySymbol,
  fetchReportsOverview,
  type Currency,
  type ReportsGranularity,
  type ReportsSeriesPoint,
} from '@/app/api';
import { buildNivoTheme } from './nivoTheme';

type MetricSelection = 'revenue' | 'orders' | 'both';
type MetricKey = 'revenue' | 'orders';
type ChartKind = 'line' | 'bar';

const LINE_DEFAULT_THRESHOLD = 20;

interface RevenueChartProps {
  series: ReportsSeriesPoint[];
  granularity: ReportsGranularity;
  currency: Currency;
  previousRange: { date_from: string; date_to: string };
}

function accumulate(points: ReportsSeriesPoint[]): ReportsSeriesPoint[] {
  let revenue = 0;
  let orders = 0;
  return points.map((point) => {
    revenue += point.revenue;
    orders += point.orders;
    return { ...point, revenue, orders };
  });
}

function formatBucket(date: string, granularity: ReportsGranularity): string {
  const [year, month, day] = date.split('-').map(Number);
  if (granularity === 'month') {
    return new Date(Date.UTC(year, month - 1, 1)).toLocaleDateString('es-AR', {
      month: 'short',
      year: '2-digit',
      timeZone: 'UTC',
    });
  }
  return `${String(day).padStart(2, '0')}/${String(month).padStart(2, '0')}`;
}

function tickValues(dates: string[]): string[] {
  if (dates.length <= 10) return dates;
  const step = Math.ceil(dates.length / 8);
  return dates.filter(
    (_, index) => index % step === 0 || index === dates.length - 1,
  );
}

function MetricChart({
  metric,
  current,
  previous,
  granularity,
  currency,
  kind,
  compare,
}: {
  metric: MetricKey;
  current: ReportsSeriesPoint[];
  previous: ReportsSeriesPoint[] | null;
  granularity: ReportsGranularity;
  currency: Currency;
  kind: ChartKind;
  compare: boolean;
}) {
  const theme = useTheme();
  const nivoTheme = useMemo(() => buildNivoTheme(theme), [theme]);
  const palette = theme.vars?.palette ?? theme.palette;
  const accent = palette.primary.main;
  const secondary = palette.ink;
  const slate = palette.slate;

  const valueOf = (point: ReportsSeriesPoint) =>
    metric === 'revenue' ? point.revenue : point.orders;

  const dates = current.map((point) => point.date);
  const ticks = tickValues(dates);

  const formatValue = (value: number | null) =>
    value == null
      ? '—'
      : metric === 'revenue'
        ? `${currencySymbol(currency)}${value.toLocaleString('es-AR', {
            maximumFractionDigits: 0,
          })}`
        : value.toLocaleString('es-AR');

  const formatAxis = (value: number) =>
    metric === 'revenue'
      ? `${currencySymbol(currency)}${value.toLocaleString('es-AR', {
          notation: 'compact',
          maximumFractionDigits: 1,
        })}`
      : value.toLocaleString('es-AR', {
          notation: 'compact',
          maximumFractionDigits: 1,
        });

  const legend = compare
    ? [
        {
          anchor: 'bottom-right' as const,
          direction: 'row' as const,
          translateY: 52,
          itemsSpacing: 12,
          itemWidth: 70,
          itemHeight: 14,
          symbolSize: 8,
          itemTextColor: slate,
          symbolShape: kind === 'line' ? ('circle' as const) : ('square' as const),
        },
      ]
    : [];

  const barLegend = compare
    ? [
        {
          ...legend[0],
          dataFrom: 'keys' as const,
        },
      ]
    : [];

  const ariaLabel =
    metric === 'revenue'
      ? 'Evolución de ingresos'
      : 'Evolución de cantidad de pedidos';

  if (kind === 'bar') {
    const data = current.map((point, index) => {
      const row: Record<string, string | number> = {
        date: point.date,
        Actual: valueOf(point),
      };
      if (compare) {
        const prior = previous?.[index];
        row.Anterior = prior ? valueOf(prior) : 0;
      }
      return row;
    });

    return (
      <div
        className="h-[260px] w-full"
        data-testid={`revenue-chart-${metric}-bar`}
        aria-label={ariaLabel}
      >
        <ResponsiveBar
          data={data}
          keys={compare ? ['Actual', 'Anterior'] : ['Actual']}
          indexBy="date"
          margin={{ top: 12, right: 16, bottom: compare ? 64 : 44, left: 58 }}
          padding={0.28}
          groupMode="grouped"
          valueScale={{ type: 'linear' }}
          indexScale={{ type: 'band', round: true }}
          colors={[accent, secondary]}
          borderRadius={2}
          enableLabel={false}
          axisBottom={{
            tickSize: 0,
            tickPadding: 8,
            tickRotation: dates.length > 16 ? -45 : 0,
            tickValues: ticks,
            format: (value) => formatBucket(String(value), granularity),
          }}
          axisLeft={{
            tickSize: 0,
            tickPadding: 8,
            format: (value) => formatAxis(Number(value)),
          }}
          enableGridX={false}
          gridYValues={4}
          valueFormat={formatValue}
          theme={nivoTheme}
          legends={barLegend}
          role="img"
          ariaLabel={ariaLabel}
          animate={false}
        />
      </div>
    );
  }

  const lineData: { id: string; data: { x: string; y: number | null }[] }[] = [
    {
      id: 'Actual',
      data: current.map((point) => ({
        x: point.date,
        y: valueOf(point),
      })),
    },
  ];

  if (compare) {
    lineData.push({
      id: 'Anterior',
      data: current.map((point, index) => {
        const prior = previous?.[index];
        return {
          x: point.date,
          y: prior ? valueOf(prior) : null,
        };
      }),
    });
  }

  return (
    <div
      className="h-[260px] w-full"
      data-testid={`revenue-chart-${metric}-line`}
      aria-label={ariaLabel}
    >
      <ResponsiveLine
        data={lineData}
        margin={{ top: 12, right: 18, bottom: compare ? 64 : 44, left: 58 }}
        xScale={{ type: 'point' }}
        yScale={{ type: 'linear', min: 0, max: 'auto', stacked: false }}
        curve="monotoneX"
        axisBottom={{
          tickSize: 0,
          tickPadding: 8,
          tickRotation: dates.length > 16 ? -45 : 0,
          tickValues: ticks,
          format: (value) => formatBucket(String(value), granularity),
        }}
        axisLeft={{
          tickSize: 0,
          tickPadding: 8,
          tickValues: 4,
          format: (value) => formatAxis(Number(value)),
        }}
        enableGridX={false}
        colors={[accent, secondary]}
        lineWidth={2}
        enablePoints={dates.length <= LINE_DEFAULT_THRESHOLD + 1}
        pointSize={6}
        pointColor={{ theme: 'background' }}
        pointBorderWidth={2}
        pointBorderColor={{ from: 'serieColor' }}
        useMesh
        xFormat={(value) => formatBucket(String(value), granularity)}
        yFormat={formatValue}
        theme={nivoTheme}
        legends={legend}
        role="img"
        ariaLabel={ariaLabel}
        animate={false}
      />
    </div>
  );
}

export default function RevenueChart({
  series,
  granularity,
  currency,
  previousRange,
}: RevenueChartProps) {
  const [metric, setMetric] = useState<MetricSelection>('revenue');
  const [compare, setCompare] = useState(false);
  const [cumulative, setCumulative] = useState(false);
  const autoKind: ChartKind =
    series.length > LINE_DEFAULT_THRESHOLD ? 'line' : 'bar';
  const [kind, setKind] = useState<ChartKind>(autoKind);
  const touched = useRef(false);

  useEffect(() => {
    if (!touched.current) {
      setKind(series.length > LINE_DEFAULT_THRESHOLD ? 'line' : 'bar');
    }
  }, [series.length]);

  const previousQuery = useQuery({
    queryKey: [
      'reports-overview-previous',
      previousRange.date_from,
      previousRange.date_to,
      granularity,
    ],
    queryFn: () =>
      fetchReportsOverview({
        date_from: previousRange.date_from,
        date_to: previousRange.date_to,
        granularity,
      }),
    enabled: compare,
    retry: false,
  });

  const current = useMemo(
    () => (cumulative ? accumulate(series) : series),
    [cumulative, series],
  );
  const previous = useMemo(() => {
    const previousSeries = previousQuery.data?.series;
    if (!previousSeries) return null;
    return cumulative ? accumulate(previousSeries) : previousSeries;
  }, [cumulative, previousQuery.data?.series]);

  const title =
    metric === 'revenue'
      ? 'Evolución de ingresos'
      : metric === 'orders'
        ? 'Evolución de pedidos'
        : 'Evolución de ingresos y pedidos';

  return (
    <section className="card rounded-md border border-line bg-snow p-4">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        <h2 className="text-[0.95rem] font-semibold">{title}</h2>
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5">
          <ToggleButtonGroup
            size="small"
            exclusive
            value={metric}
            onChange={(_, value: MetricSelection | null) => {
              if (value) setMetric(value);
            }}
            aria-label="Métrica"
          >
            <ToggleButton value="revenue">Ingresos</ToggleButton>
            <ToggleButton value="orders">Pedidos</ToggleButton>
            <ToggleButton value="both">Ambos</ToggleButton>
          </ToggleButtonGroup>
          <ToggleButtonGroup
            size="small"
            exclusive
            value={kind}
            onChange={(_, value: ChartKind | null) => {
              if (value) {
                touched.current = true;
                setKind(value);
              }
            }}
            aria-label="Tipo de gráfico"
          >
            <ToggleButton value="line">Línea</ToggleButton>
            <ToggleButton value="bar">Barras</ToggleButton>
          </ToggleButtonGroup>
          <FormControlLabel
            control={
              <Switch
                size="small"
                checked={cumulative}
                onChange={(event) => setCumulative(event.target.checked)}
                inputProps={{ 'aria-label': 'Acumulado' }}
              />
            }
            label={<span className="text-[0.8rem] text-slate">Acumulado</span>}
          />
          <FormControlLabel
            control={
              <Switch
                size="small"
                checked={compare}
                onChange={(event) => setCompare(event.target.checked)}
                inputProps={{ 'aria-label': 'Comparar período anterior' }}
              />
            }
            label={
              <span className="text-[0.8rem] text-slate">Comparar período anterior</span>
            }
          />
        </div>
      </div>

      {compare && previousQuery.isError && (
        <p className="mb-1 text-[0.8rem] text-error">
          No se pudo cargar el período anterior.
        </p>
      )}

      {metric === 'both' ? (
        <div className="flex flex-col gap-1">
          <h3 className="text-[0.82rem] font-medium text-slate">Ingresos</h3>
          <MetricChart
            metric="revenue"
            current={current}
            previous={previous}
            granularity={granularity}
            currency={currency}
            kind={kind}
            compare={compare}
          />
          <h3 className="mt-2 text-[0.82rem] font-medium text-slate">Pedidos</h3>
          <MetricChart
            metric="orders"
            current={current}
            previous={previous}
            granularity={granularity}
            currency={currency}
            kind={kind}
            compare={compare}
          />
        </div>
      ) : (
        <MetricChart
          metric={metric}
          current={current}
          previous={previous}
          granularity={granularity}
          currency={currency}
          kind={kind}
          compare={compare}
        />
      )}
    </section>
  );
}
