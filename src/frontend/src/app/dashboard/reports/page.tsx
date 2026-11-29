'use client';

import { useState } from 'react';
import type { ReactNode } from 'react';
import { Button, Skeleton, TextField, ToggleButton, ToggleButtonGroup } from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import ProtectedRoute from '@/app/protected-route';
import {
  currencySymbol,
  downloadReportsCsv,
  fetchReportsOverview,
  type Currency,
  type ReportsGranularity,
  type ReportsOverview,
} from '@/app/api';
import FilamentsTreemap from '@/components/reports/FilamentsTreemap';
import RevenueChart from '@/components/reports/RevenueChart';
import StatusDonut from '@/components/reports/StatusDonut';
import TopProductsPodium from '@/components/reports/TopProductsPodium';
import { FilamentIcon } from '@/components/FilamentIcon';

const INVALID_RANGE = 'La fecha inicial no puede ser posterior a la fecha final.';
const EXPORT_ERROR = 'No se pudo exportar el reporte.';

function utcToday(): Date {
  const now = new Date();
  return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
}

function isoDate(value: Date): string {
  return value.toISOString().slice(0, 10);
}

function addDays(value: Date, days: number): Date {
  return new Date(value.getTime() + days * 24 * 60 * 60 * 1000);
}

function lastDaysRange(days: number): { from: string; to: string } {
  const to = utcToday();
  return { from: isoDate(addDays(to, -(days - 1))), to: isoDate(to) };
}

type PresetKey = 'this_month' | 'last_month' | 'last_30' | 'last_90';

const PRESETS: { key: PresetKey; label: string }[] = [
  { key: 'this_month', label: 'Este mes' },
  { key: 'last_month', label: 'Mes pasado' },
  { key: 'last_30', label: 'Últimos 30 días' },
  { key: 'last_90', label: 'Últimos 90 días' },
];

function presetRange(preset: PresetKey): { from: string; to: string } {
  const today = utcToday();
  if (preset === 'this_month') {
    return {
      from: isoDate(new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), 1))),
      to: isoDate(today),
    };
  }
  if (preset === 'last_month') {
    const lastDay = new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), 0));
    return {
      from: isoDate(
        new Date(Date.UTC(lastDay.getUTCFullYear(), lastDay.getUTCMonth(), 1)),
      ),
      to: isoDate(lastDay),
    };
  }
  return lastDaysRange(preset === 'last_90' ? 90 : 30);
}

function formatMoney(value: number, currency: Currency): string {
  return `${currencySymbol(currency)}${value.toLocaleString('es-AR', {
    maximumFractionDigits: 0,
  })}`;
}

function formatGrams(value: number): string {
  return `${value.toLocaleString('es-AR', { maximumFractionDigits: 2 })} g`;
}

function KpiCell({
  label,
  value,
  accent,
}: {
  label: string;
  value: string;
  accent?: boolean;
}) {
  return (
    <div className="border-line p-2.5 [&:nth-of-type(odd)]:border-r sm:border-r sm:last:border-r-0">
      <div
        className={`font-mono text-[2.1rem] font-medium leading-[1.1] tabular-nums ${
          accent ? 'text-primary' : 'text-ink'
        }`}
      >
        {value}
      </div>
      <span className="mt-1 block text-[0.78rem] font-medium text-slate">{label}</span>
    </div>
  );
}

function GrowthBadge({ value, testId }: { value: number | null; testId: string }) {
  const text =
    value == null || !Number.isFinite(value)
      ? '—'
      : `${value > 0 ? '+' : ''}${value.toFixed(1)}%`;
  const tone =
    value == null || !Number.isFinite(value)
      ? 'text-slate'
      : value > 0
        ? 'text-success'
        : value < 0
          ? 'text-error'
          : 'text-slate';
  return (
    <span
      data-testid={testId}
      className={`ml-1.5 font-mono text-[0.78rem] font-semibold tabular-nums ${tone}`}
    >
      {text}
    </span>
  );
}

function FinancialMetric({
  label,
  value,
  badge,
}: {
  label: string;
  value: string;
  badge?: ReactNode;
}) {
  return (
    <div className="rounded-md border border-line bg-plate/40 p-2.5">
      <span className="block text-[0.76rem] font-medium text-slate">{label}</span>
      <span className="mt-0.5 flex items-baseline font-mono text-[1.35rem] font-medium tabular-nums text-ink">
        {value}
        {badge}
      </span>
    </div>
  );
}

function ReportsSkeleton() {
  return (
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-2 overflow-hidden card rounded-md border border-line bg-snow sm:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="p-2.5">
            <Skeleton variant="text" width={90} height={40} />
            <Skeleton variant="text" width={120} />
          </div>
        ))}
      </div>
      <Skeleton variant="rounded" height={190} sx={{ borderRadius: 2 }} />
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <Skeleton variant="rounded" height={220} sx={{ borderRadius: 2 }} />
        <Skeleton variant="rounded" height={220} sx={{ borderRadius: 2 }} />
      </div>
      <Skeleton variant="rounded" height={260} sx={{ borderRadius: 2 }} />
    </div>
  );
}

function FinancialSection({ overview }: { overview: ReportsOverview }) {
  const { financial, range } = overview;
  const current = financial.current;
  const growth = financial.growth;
  const currency = range.currency;
  const empty =
    current.cohort_orders === 0 &&
    current.delivered_orders === 0 &&
    current.unbudgeted_delivered === 0;

  return (
    <section
      aria-label="Progreso financiero"
      data-testid="financial-section"
      className="card rounded-md border border-line bg-snow p-4"
    >
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-1">
        <h2 className="text-[1.05rem] font-semibold">Progreso financiero</h2>
        <p className="font-mono text-[0.76rem] text-slate">
          {financial.previous_range.date_from} → {financial.previous_range.date_to}
        </p>
      </div>

      {empty && (
        <p className="mb-2 rounded-md border border-line bg-plate/40 px-2.5 py-1.5 text-[0.85rem] text-slate">
          Sin movimientos financieros en este rango
        </p>
      )}

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <FinancialMetric
          label="Ingresos"
          value={formatMoney(current.revenue, currency)}
        />
        <FinancialMetric label="Costos" value={formatMoney(current.cost, currency)} />
        <FinancialMetric
          label="Ganancia bruta"
          value={formatMoney(current.gross_profit, currency)}
          badge={
            <GrowthBadge
              value={growth.gross_profit_pct}
              testId="growth-gross_profit"
            />
          }
        />
        <FinancialMetric
          label="Margen %"
          value={`${current.margin_pct.toFixed(1)}%`}
        />
        <FinancialMetric
          label="Ticket promedio"
          value={formatMoney(current.average_ticket, currency)}
          badge={
            <GrowthBadge
              value={growth.average_ticket_pct}
              testId="growth-average_ticket"
            />
          }
        />
        <FinancialMetric
          label="Pedidos entregados"
          value={String(current.delivered_orders)}
          badge={
            <GrowthBadge
              value={growth.delivered_orders_pct}
              testId="growth-delivered_orders"
            />
          }
        />
        <FinancialMetric
          label="Sin presupuesto"
          value={String(current.unbudgeted_delivered)}
        />
      </div>
      <p className="mt-2 text-[0.76rem] text-slate">
        Sin presupuesto: pedidos impresos en el rango que todavía no tienen un
        presupuesto asociado.
      </p>
    </section>
  );
}

function ReportBody({ overview }: { overview: ReportsOverview }) {
  const { kpis, series, range } = overview;
  const emptyRange = kpis.orders === 0 && overview.materials.total_grams === 0;

  return (
    <div className="flex flex-col gap-3">
      {emptyRange && (
        <p className="rounded-md border border-line bg-plate/50 px-3 py-2 text-[0.9rem] text-slate">
          Sin datos en este rango
        </p>
      )}

      <div className="grid grid-cols-2 overflow-hidden card rounded-md border border-line bg-snow sm:grid-cols-4">
        <KpiCell label="Ingresos" value={formatMoney(kpis.revenue, range.currency)} accent />
        <KpiCell label="Pedidos" value={String(kpis.orders)} />
        <KpiCell
          label="Ticket promedio"
          value={formatMoney(kpis.average_ticket, range.currency)}
        />
        <KpiCell label="Cancelados" value={String(kpis.cancelled_orders)} />
      </div>

      <section aria-label="Dónde nos conocieron" className="card rounded-md border border-line bg-snow p-4">
        <h2 className="mb-2 text-[0.95rem] font-semibold">Dónde nos conocieron</h2>
        {(overview.referral_sources ?? []).map((source) => (
          <div key={source.source} className="grid grid-cols-[minmax(8rem,1fr)_auto_auto] items-center gap-3 border-b border-line py-1.5 text-[0.85rem] last:border-b-0">
            <span>{source.label}</span>
            <span className="font-mono tabular-nums">{source.orders} pedidos</span>
            <span className="w-14 text-right font-mono tabular-nums text-slate">{source.share_pct.toFixed(1)}%</span>
          </div>
        ))}
      </section>

      <RevenueChart
        series={series}
        granularity={range.granularity}
        currency={range.currency}
        previousRange={overview.financial.previous_range}
      />

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div className="card rounded-md border border-line bg-snow p-4">
          <h2 className="mb-2 text-[0.95rem] font-semibold">Categorías</h2>
          {overview.by_category.map((item) => (
            <div
              key={item.category}
              className="flex items-center justify-between gap-2 border-b border-line py-1.5 last:border-b-0"
            >
              <span className="text-[0.88rem]">
                {item.category === 'print' ? 'Impresión 3D' : 'Productos'}
              </span>
              <span className="flex items-center gap-2 font-mono text-[0.78rem] text-slate">
                <span>{item.orders} pedidos</span>
                <span className="text-ink">{formatMoney(item.revenue, range.currency)}</span>
              </span>
            </div>
          ))}
        </div>

        <div className="card rounded-md border border-line bg-snow p-4">
          <h2 className="mb-2 text-[0.95rem] font-semibold">Estados</h2>
          <StatusDonut data={overview.by_status} currency={range.currency} />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-[1fr_1.2fr]">
        <div className="card rounded-md border border-line bg-snow p-4">
          <h2 className="mb-2 text-[0.95rem] font-semibold">Producción</h2>
          <div className="grid grid-cols-2 gap-2">
            <div className="rounded-md border border-line bg-plate/40 p-2.5">
              <span className="block text-[0.76rem] text-slate">Entregados</span>
              <span className="font-mono text-[1.5rem] font-medium tabular-nums text-ink">
                {overview.production.delivered_orders}
              </span>
            </div>
            <div className="rounded-md border border-line bg-plate/40 p-2.5">
              <span className="block text-[0.76rem] text-slate">Ciclo promedio</span>
              <span className="font-mono text-[1.5rem] font-medium tabular-nums text-ink">
                {overview.production.average_cycle_days.toFixed(1)} días
              </span>
            </div>
          </div>
        </div>

        <div className="card rounded-md border border-line bg-snow p-4">
          <h2 className="mb-2 text-[0.95rem] font-semibold">Mejores clientes</h2>
          {overview.top_customers.length === 0 ? (
            <p className="text-[0.88rem] text-slate">Sin clientes en este rango.</p>
          ) : (
            overview.top_customers.map((customer, index) => (
              <div
                key={customer.customer_id}
                className="flex items-center justify-between gap-2 border-b border-line py-1.5 last:border-b-0"
              >
                <span className="flex min-w-0 items-center gap-2">
                  <span className="font-mono text-[0.75rem] text-slate">
                    {index + 1}
                  </span>
                  <span className="truncate text-[0.88rem]">{customer.customer_name}</span>
                </span>
                <span className="flex shrink-0 items-center gap-2 font-mono text-[0.78rem] text-slate">
                  <span>{customer.orders} pedidos</span>
                  <span className="text-ink">
                    {formatMoney(customer.revenue, range.currency)}
                  </span>
                </span>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="card rounded-md border border-line bg-snow p-4">
        <div className="mb-2 flex flex-wrap items-baseline justify-between gap-1">
          <h2 className="text-[0.95rem] font-semibold">Productos más vendidos</h2>
          <p className="font-mono text-[0.76rem] text-slate">
            Top {overview.top_products.length}
          </p>
        </div>
        <TopProductsPodium data={overview.top_products} currency={range.currency} />
      </div>

      <FinancialSection overview={overview} />

      <div className="card rounded-md border border-line bg-snow p-4">
        <div className="mb-2 flex flex-wrap items-baseline justify-between gap-1">
          <h2 className="text-[0.95rem] font-semibold">Filamentos</h2>
          <p className="font-mono text-[0.8rem] text-slate">
            Total: {formatGrams(overview.materials.total_grams)}
          </p>
        </div>
        <FilamentsTreemap data={overview.materials.by_filament} />
        {overview.materials.by_filament.length > 0 && (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full border-collapse text-left text-[0.85rem]">
              <thead>
                <tr className="border-b border-line text-[0.75rem] uppercase tracking-[0.06em] text-slate">
                  <th className="py-1.5 pr-2 font-medium">Color</th>
                  <th className="py-1.5 pr-2 font-medium">Tipo</th>
                  <th className="py-1.5 pr-2 font-medium">Marca</th>
                  <th className="py-1.5 pr-2 font-medium">Gramos</th>
                  <th className="py-1.5 font-medium">Movimientos</th>
                </tr>
              </thead>
              <tbody>
                {overview.materials.by_filament.map((item, index) => (
                  <tr
                    key={`${item.filament_type}-${item.brand}-${item.color_name ?? ''}-${index}`}
                    className="border-b border-line last:border-b-0"
                  >
                    <td className="py-1.5 pr-2">
                      <div className="flex items-center gap-1.5">
                        {item.color_hex && (
                          <span className="shrink-0 flex items-center">
                            <FilamentIcon
                              color={item.color_hex}
                              size={18}
                              hole="var(--mui-palette-background-paper, #FFFFFF)"
                            />
                          </span>
                        )}
                        <span>{item.color_name || '—'}</span>
                      </div>
                    </td>
                    <td className="py-1.5 pr-2">{item.filament_type}</td>
                    <td className="py-1.5 pr-2">{item.brand || '—'}</td>
                    <td className="py-1.5 pr-2 font-mono tabular-nums">
                      {formatGrams(item.grams)}
                    </td>
                    <td className="py-1.5 font-mono tabular-nums">{item.movements}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export default function ReportsPage() {
  const initial = lastDaysRange(30);
  const [dateFrom, setDateFrom] = useState(initial.from);
  const [dateTo, setDateTo] = useState(initial.to);
  const [granularity, setGranularity] = useState<ReportsGranularity>('day');
  const [exportError, setExportError] = useState('');
  const [exporting, setExporting] = useState(false);

  const invalid = dateFrom > dateTo;
  const params = { date_from: dateFrom, date_to: dateTo, granularity };

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['reports-overview', dateFrom, dateTo, granularity],
    queryFn: () => fetchReportsOverview(params),
    enabled: !invalid,
    retry: false,
  });

  const applyPreset = (preset: PresetKey) => {
    const range = presetRange(preset);
    setDateFrom(range.from);
    setDateTo(range.to);
  };

  const handleExport = async () => {
    if (invalid) return;
    setExporting(true);
    setExportError('');
    try {
      const { blob, filename } = await downloadReportsCsv(params);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (error) {
      setExportError(error instanceof Error ? error.message : EXPORT_ERROR);
    } finally {
      setExporting(false);
    }
  };

  return (
    <ProtectedRoute>
      <div className="mx-auto flex w-full max-w-[1200px] flex-col gap-3 py-4">
        <div className="flex flex-wrap items-end justify-between gap-1.5">
          <div>
            <h1 className="text-[2rem] font-bold leading-[1.15] tracking-[-0.01em]">
              Reportes
            </h1>
            <p className="mt-0.75 text-[0.95rem] text-slate">
              Actividad, producción y resultado del taller en el rango elegido.
            </p>
          </div>
          <Button
            variant="contained"
            onClick={() => void handleExport()}
            disabled={invalid || exporting || isLoading}
          >
            Exportar CSV
          </Button>
        </div>

        <div className="card rounded-md border border-line bg-snow p-3">
          <div className="flex flex-wrap items-end gap-2">
            <div className="flex flex-wrap gap-1">
              {PRESETS.map((preset) => (
                <Button
                  key={preset.key}
                  size="small"
                  variant="outlined"
                  onClick={() => applyPreset(preset.key)}
                >
                  {preset.label}
                </Button>
              ))}
            </div>
            <TextField
              label="Desde"
              type="date"
              size="small"
              value={dateFrom}
              onChange={(event) => setDateFrom(event.target.value)}
              InputLabelProps={{ shrink: true }}
            />
            <TextField
              label="Hasta"
              type="date"
              size="small"
              value={dateTo}
              onChange={(event) => setDateTo(event.target.value)}
              InputLabelProps={{ shrink: true }}
            />
            <ToggleButtonGroup
              size="small"
              exclusive
              value={granularity}
              onChange={(_, value: ReportsGranularity | null) => {
                if (value) setGranularity(value);
              }}
              aria-label="Granularidad"
            >
              <ToggleButton value="day">Día</ToggleButton>
              <ToggleButton value="month">Mes</ToggleButton>
            </ToggleButtonGroup>
          </div>
          {invalid && (
            <p role="alert" className="mt-2 text-[0.85rem] text-error">
              {INVALID_RANGE}
            </p>
          )}
          {exportError && (
            <p role="alert" className="mt-2 text-[0.85rem] text-error">
              {exportError}
            </p>
          )}
        </div>

        {invalid ? null : isLoading ? (
          <ReportsSkeleton />
        ) : isError || !data ? (
          <div className="card flex flex-col items-start gap-2 rounded-md border border-line bg-snow p-4">
            <p className="text-[0.95rem] font-semibold">No se pudo cargar el reporte.</p>
            <Button variant="outlined" onClick={() => void refetch()}>
              Reintentar
            </Button>
          </div>
        ) : (
          <ReportBody overview={data} />
        )}
      </div>
    </ProtectedRoute>
  );
}
