'use client';

import { useTheme } from '@mui/material';
import { currencySymbol, type Currency, type ReportsTopProduct } from '@/app/api';

interface TopProductsPodiumProps {
  data: ReportsTopProduct[];
  currency: Currency;
}

function formatMoney(value: number, currency: Currency): string {
  return `${currencySymbol(currency)}${value.toLocaleString('es-AR', {
    maximumFractionDigits: 0,
  })}`;
}

export default function TopProductsPodium({ data, currency }: TopProductsPodiumProps) {
  const theme = useTheme();
  const palette = theme.vars?.palette ?? theme.palette;
  const isDark = theme.palette.mode === 'dark';

  const podium = data.slice(0, 3);
  const rest = data.slice(3);
  const maxRevenue = Math.max(...podium.map((item) => item.revenue), 1);

  if (data.length === 0) {
    return <p className="text-[0.88rem] text-slate">Sin productos vendidos en este rango.</p>;
  }

  if (podium.length === 1) {
    const product = podium[0];
    const rank = 1;
    const height = 150;
    const background = 'var(--mui-palette-primary-main)';
    const textColor = 'var(--mui-palette-primary-contrastText, #FFFFFF)';

    return (
      <div
        data-testid="top-products-podium"
        aria-label="Podio de productos más vendidos"
        className="rounded-md border border-line bg-plate/30 p-3"
      >
        <div className="flex justify-center">
          <div
            data-testid={`podium-rank-${rank}`}
            className="flex w-full max-w-[220px] min-w-0 flex-col items-center"
          >
            <div
              className="flex w-full flex-col items-center justify-between rounded-t-md px-1.5 py-2 text-center shadow-sm"
              style={{
                height,
                backgroundColor: background,
                color: textColor,
                boxShadow: `0 0 0 1px ${palette.primary.main}, 0 8px 20px -12px ${palette.primary.main}`,
              }}
            >
              <span className="font-mono text-[1.5rem] font-bold leading-none">{rank}</span>
              <span className="font-mono text-[0.68rem] font-semibold leading-tight">
                {formatMoney(product.revenue, currency)}
              </span>
            </div>
            <div className="min-h-[3.3rem] w-full border-t border-line px-1 pt-2 text-center">
              <p className="line-clamp-2 text-[0.8rem] font-semibold leading-snug">
                {product.name}
              </p>
              <p className="mt-0.5 font-mono text-[0.7rem] text-slate">
                {product.quantity} u.
              </p>
            </div>
          </div>
        </div>

        {rest.length > 0 && (
          <div data-testid="top-products-list" className="mt-3">
            {rest.map((item, index) => {
              const rank = index + 4;
              return (
                <div
                  key={item.product_id ?? `${item.name}-${rank}`}
                  className="flex items-center justify-between gap-2 border-b border-line py-1.5 last:border-b-0"
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="font-mono text-[0.75rem] text-slate">{rank}</span>
                    <span className="truncate text-[0.85rem]">{item.name}</span>
                  </span>
                  <span className="flex shrink-0 items-center gap-2 font-mono text-[0.76rem] text-slate">
                    <span>{item.quantity} u.</span>
                    <span className="text-ink">{formatMoney(item.revenue, currency)}</span>
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  const columns = [podium[1] ?? null, podium[0] ?? null, podium[2] ?? null];
  const rankForColumn = [2, 1, 3];

  return (
    <div
      data-testid="top-products-podium"
      aria-label="Podio de productos más vendidos"
      className="rounded-md border border-line bg-plate/30 p-3"
    >
      <div className="grid grid-cols-3 items-end gap-2">
        {columns.map((product, index) => {
          if (!product) return <div key={`empty-${index}`} aria-hidden />;

          const rank = rankForColumn[index];
          const ratio = Math.max(product.revenue / maxRevenue, 0);
          const height = 96 + Math.round(ratio * 78);
          const background =
            rank === 1
              ? 'var(--mui-palette-primary-main)'
              : rank === 2
                ? isDark
                  ? 'color-mix(in srgb, var(--mui-palette-primary-main) 70%, #000000)'
                  : 'color-mix(in srgb, var(--mui-palette-primary-main) 72%, #ffffff)'
                : isDark
                  ? 'color-mix(in srgb, var(--mui-palette-primary-main) 48%, #000000)'
                  : 'color-mix(in srgb, var(--mui-palette-primary-main) 46%, #ffffff)';
          const textColor =
            rank === 1
              ? 'var(--mui-palette-primary-contrastText, #FFFFFF)'
              : isDark
                ? '#FFFFFF'
                : 'var(--mui-palette-text-primary, #111827)';

          return (
            <div
              key={product.product_id ?? `${product.name}-${rank}`}
              data-testid={`podium-rank-${rank}`}
              className="flex min-w-0 flex-col items-center"
            >
              <div
                className="flex w-full flex-col items-center justify-between rounded-t-md px-1.5 py-2 text-center shadow-sm"
                style={{
                  height,
                  backgroundColor: background,
                  color: textColor,
                  boxShadow:
                    rank === 1
                      ? `0 0 0 1px ${palette.primary.main}, 0 8px 20px -12px ${palette.primary.main}`
                      : undefined,
                }}
              >
                <span className="font-mono text-[1.5rem] font-bold leading-none">{rank}</span>
                <span className="font-mono text-[0.68rem] font-semibold leading-tight">
                  {formatMoney(product.revenue, currency)}
                </span>
              </div>
              <div className="min-h-[3.3rem] w-full border-t border-line px-1 pt-2 text-center">
                <p className="line-clamp-2 text-[0.8rem] font-semibold leading-snug">
                  {product.name}
                </p>
                <p className="mt-0.5 font-mono text-[0.7rem] text-slate">
                  {product.quantity} u.
                </p>
              </div>
            </div>
          );
        })}
      </div>

      {rest.length > 0 && (
        <div data-testid="top-products-list" className="mt-3">
          {rest.map((product, index) => {
            const rank = index + 4;
            return (
              <div
                key={product.product_id ?? `${product.name}-${rank}`}
                className="flex items-center justify-between gap-2 border-b border-line py-1.5 last:border-b-0"
              >
                <span className="flex min-w-0 items-center gap-2">
                  <span className="font-mono text-[0.75rem] text-slate">{rank}</span>
                  <span className="truncate text-[0.85rem]">{product.name}</span>
                </span>
                <span className="flex shrink-0 items-center gap-2 font-mono text-[0.76rem] text-slate">
                  <span>{product.quantity} u.</span>
                  <span className="text-ink">{formatMoney(product.revenue, currency)}</span>
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
