import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@mui/material/styles';
import { buildTheme } from '@/app/theme';
import type { ReportsOverview } from '@/app/api';
import { OrderStatuses } from '@/utils/order';
import * as api from '@/app/api';

vi.mock('next/navigation', () => ({
  usePathname: () => '/dashboard/reports',
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock('@/app/protected-route', () => ({
  default: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

vi.mock('@/app/auth-context', () => ({
  useAuth: () => ({
    user: {
      id: 'user-1',
      email: 'maker@example.com',
      name: 'Maker Test',
      business_name: null,
      primary_color: null,
      logo_url: null,
      favicon_url: null,
      currency: 'ARS',
    },
    loading: false,
    login: vi.fn(),
    verifyOtp: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  }),
}));

vi.mock('@/app/api', async (importOriginal) => {
  const actual = await importOriginal<typeof api>();
  return {
    ...actual,
    fetchReportsOverview: vi.fn(),
    downloadReportsCsv: vi.fn(),
    fetchLowStock: vi.fn(),
    fetchDashboardSummary: vi.fn(),
  };
});

function utcToday(): Date {
  const now = new Date();
  return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
}

function isoDate(value: Date): string {
  return value.toISOString().slice(0, 10);
}

function addDaysIso(value: string, days: number): string {
  const base = new Date(`${value}T00:00:00Z`);
  return isoDate(new Date(base.getTime() + days * 24 * 60 * 60 * 1000));
}

function defaultRange(): { from: string; to: string } {
  const to = utcToday();
  return {
    from: isoDate(new Date(to.getTime() - 29 * 24 * 60 * 60 * 1000)),
    to: isoDate(to),
  };
}

function overview(overrides: Partial<ReportsOverview> = {}): ReportsOverview {
  return {
    as_of: '2026-11-15T12:00:00Z',
    range: {
      date_from: '2026-10-17',
      date_to: '2026-11-15',
      granularity: 'day',
      currency: 'ARS',
    },
    kpis: {
      orders: 3,
      revenue: 1500,
      average_ticket: 500,
      cancelled_orders: 1,
      cancellation_rate: 25,
    },
    series: [
      { date: '2026-10-17', orders: 1, revenue: 500 },
      { date: '2026-10-18', orders: 2, revenue: 1000 },
    ],
    by_category: [
      { category: 'print', orders: 2, revenue: 1200 },
      { category: 'product', orders: 1, revenue: 300 },
    ],
    by_status: [
      { status: OrderStatuses.NEW, orders: 1, revenue: 500 },
      { status: OrderStatuses.DELIVERED, orders: 2, revenue: 1000 },
    ],
    referral_sources: [
      { source: 'instagram', label: 'Instagram', orders: 2, share_pct: 66.7 },
      { source: 'missing', label: 'Sin dato', orders: 1, share_pct: 33.3 },
    ],
    production: { delivered_orders: 2, average_cycle_days: 1.5 },
    financial: {
      current: {
        revenue: 1200,
        cost: 800,
        gross_profit: 400,
        margin_pct: 33.3,
        average_ticket: 600,
        cohort_orders: 2,
        delivered_orders: 2,
        unbudgeted_delivered: 1,
      },
      previous: {
        revenue: 1000,
        cost: 700,
        gross_profit: 300,
        margin_pct: 30,
        average_ticket: 500,
        cohort_orders: 2,
        delivered_orders: 1,
        unbudgeted_delivered: 0,
      },
      growth: {
        gross_profit_pct: 33.3,
        average_ticket_pct: 20,
        delivered_orders_pct: 100,
      },
      previous_range: { date_from: '2026-09-17', date_to: '2026-10-16' },
    },
    top_customers: [
      { customer_id: 'c-1', customer_name: 'Ana Gómez', orders: 2, revenue: 1000 },
    ],
    top_products: [
      {
        product_id: 'p-1',
        name: 'Llavero hexagonal',
        quantity: 3,
        revenue: 450,
      },
    ],
    materials: {
      total_grams: 150,
      by_filament: [
        { filament_type: 'PLA', brand: 'Grilon3', grams: 150, movements: 2 },
      ],
    },
    ...overrides,
  };
}

function renderWithApp(ui: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ThemeProvider theme={buildTheme(null)}>{ui}</ThemeProvider>
    </QueryClientProvider>,
  );
}

async function renderPage() {
  const { default: ReportsPage } = await import('@/app/dashboard/reports/page');
  return renderWithApp(<ReportsPage />);
}

describe('reports page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.fetchReportsOverview).mockResolvedValue(overview());
    vi.mocked(api.downloadReportsCsv).mockResolvedValue({
      blob: new Blob(['date,orders,revenue\n']),
      filename: 'reporte_test.csv',
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('shows referral counts and shares from the selected range', async () => {
    await renderPage();
    const section = await screen.findByRole('region', { name: 'Dónde nos conocieron' });
    expect(section.textContent).toContain('Instagram');
    expect(section.textContent).toContain('2 pedidos');
    expect(section.textContent).toContain('66.7%');
    expect(section.textContent).toContain('Sin dato');
  });

  it('shows Cerrado in the current-status chart', async () => {
    vi.mocked(api.fetchReportsOverview).mockResolvedValue(overview({
      by_status: [{ status: OrderStatuses.CLOSED, orders: 2, revenue: 1000 }],
    }));
    await renderPage();
    expect(await screen.findByText('Cerrado')).toBeTruthy();
  });

  it('R11 renders the nav item and the full report from one overview request', async () => {
    vi.mocked(api.fetchLowStock).mockResolvedValue({
      filaments: [],
      supplies: [],
      products: [],
      items: [],
    });
    const { default: DashboardLayout } = await import('@/app/dashboard/layout');
    renderWithApp(
      <DashboardLayout>
        <div>contenido</div>
      </DashboardLayout>,
    );
    expect((await screen.findAllByText('Reportes')).length).toBeGreaterThan(0);

    await renderPage();

    expect(await screen.findByText('Evolución de ingresos')).toBeTruthy();
    expect(screen.getAllByText('Ingresos').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Ticket promedio').length).toBeGreaterThan(0);
    expect(screen.getByText('Cancelados')).toBeTruthy();
    expect(screen.getAllByText('Impresión 3D').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Productos').length).toBeGreaterThan(0);
    expect(screen.getByText('Nuevo')).toBeTruthy();
    expect(screen.getByText('Entregado')).toBeTruthy();
    expect(screen.getByText('Ciclo promedio')).toBeTruthy();
    expect(screen.getByText('1.5 días')).toBeTruthy();
    expect(screen.getByText('Ana Gómez')).toBeTruthy();
    expect(screen.getByText('Grilon3')).toBeTruthy();
    expect(screen.getByText('Total: 150 g')).toBeTruthy();
    expect(screen.getByText('Progreso financiero')).toBeTruthy();
    expect(screen.getByText('Sin presupuesto')).toBeTruthy();
    expect(api.fetchReportsOverview).toHaveBeenCalledTimes(1);
  });

  it('R33 toggles revenue controls and loads the previous period on demand', async () => {
    const user = userEvent.setup();
    await renderPage();

    expect(await screen.findByTestId('revenue-chart-revenue-bar')).toBeTruthy();
    expect(screen.getByTestId('status-donut')).toBeTruthy();
    expect(screen.getByTestId('filaments-chart')).toBeTruthy();
    expect(await screen.findByTestId('top-products-podium')).toBeTruthy();
    expect(screen.getByText('Llavero hexagonal')).toBeTruthy();

    await user.click(screen.getByRole('button', { name: 'Línea' }));
    expect(screen.getByTestId('revenue-chart-revenue-line')).toBeTruthy();

    await user.click(screen.getByRole('button', { name: 'Pedidos' }));
    expect(screen.getByTestId('revenue-chart-orders-line')).toBeTruthy();

    await user.click(screen.getByRole('button', { name: 'Ambos' }));
    expect(screen.getByTestId('revenue-chart-revenue-line')).toBeTruthy();
    expect(screen.getByTestId('revenue-chart-orders-line')).toBeTruthy();

    await user.click(
      screen.getByRole('switch', { name: /comparar período anterior/i }),
    );
    await waitFor(() => expect(api.fetchReportsOverview).toHaveBeenCalledTimes(2));
    expect(api.fetchReportsOverview).toHaveBeenLastCalledWith({
      date_from: '2026-09-17',
      date_to: '2026-10-16',
      granularity: 'day',
    });
  });

  it('R39 renders the filament treemap and top-products podium', async () => {
    vi.mocked(api.fetchReportsOverview).mockResolvedValue(
      overview({
        top_products: [
          { product_id: 'p-1', name: 'Llavero hexagonal', quantity: 9, revenue: 9000 },
          { product_id: 'p-2', name: 'Maceta geométrica', quantity: 7, revenue: 7000 },
          { product_id: 'p-3', name: 'Soporte de celular', quantity: 5, revenue: 5000 },
          { product_id: 'p-4', name: 'Organizador', quantity: 3, revenue: 3000 },
          { product_id: 'p-5', name: 'Base para tablet', quantity: 2, revenue: 2000 },
        ],
        materials: {
          total_grams: 320,
          by_filament: [
            { filament_type: 'PLA', brand: 'Grilon3', grams: 200, movements: 4 },
            { filament_type: 'PETG', brand: 'Devil Design', grams: 120, movements: 2 },
          ],
        },
      }),
    );

    await renderPage();

    expect(await screen.findByText('Filamentos')).toBeTruthy();
    expect(screen.queryByText('Materiales')).toBeNull();
    expect(screen.getByTestId('filaments-chart')).toBeTruthy();
    expect(screen.getByTestId('top-products-podium')).toBeTruthy();
    expect(screen.getByTestId('podium-rank-1').textContent).toContain('Llavero hexagonal');
    expect(screen.getByTestId('podium-rank-2').textContent).toContain('Maceta geométrica');
    expect(screen.getByTestId('podium-rank-3').textContent).toContain('Soporte de celular');
    expect(screen.getByTestId('top-products-list').textContent).toContain('Organizador');
    expect(screen.getByTestId('top-products-list').textContent).toContain('Base para tablet');
  });

  it('R40 renders a single product podium centered without empty podium slots', async () => {
    vi.mocked(api.fetchReportsOverview).mockResolvedValue(
      overview({
        top_products: [
          { product_id: 'p-1', name: 'Llavero hexagonal', quantity: 9, revenue: 9000 },
        ],
      }),
    );

    await renderPage();

    expect(await screen.findByTestId('top-products-podium')).toBeTruthy();
    expect(screen.getByTestId('podium-rank-1').textContent).toContain('Llavero hexagonal');
    expect(screen.queryByTestId('podium-rank-2')).toBeNull();
    expect(screen.queryByTestId('podium-rank-3')).toBeNull();
    expect(screen.queryByTestId('top-products-list')).toBeNull();
  });

  it('R39 renders treemap with more than 10 filaments and multiple colors', async () => {
    const filaments = Array.from({ length: 20 }, (_, i) => ({
      filament_type: `Type-${i + 1}`,
      brand: `Brand-${i + 1}`,
      grams: (20 - i) * 100,
      movements: i + 1,
    }));

    vi.mocked(api.fetchReportsOverview).mockResolvedValue(
      overview({
        materials: {
          total_grams: filaments.reduce((acc, f) => acc + f.grams, 0),
          by_filament: filaments,
        },
      }),
    );

    await renderPage();

    expect(await screen.findByTestId('filaments-chart')).toBeTruthy();
    expect(screen.getByText('Type-1')).toBeTruthy();
    expect(screen.getByText('Type-15')).toBeTruthy();
    expect(screen.getByText('Type-20')).toBeTruthy();
  });

  it('R39 renders treemap nodes using registered filament color_hex and displays color in table', async () => {
    vi.mocked(api.fetchReportsOverview).mockResolvedValue(
      overview({
        materials: {
          total_grams: 500,
          by_filament: [
            {
              filament_type: 'PLA',
              brand: 'Grilon3',
              color_name: 'Negro Furia',
              color_hex: '#111111',
              grams: 300,
              movements: 5,
            },
            {
              filament_type: 'PETG',
              brand: 'PrintaLot',
              color_name: 'Rojo Carmín',
              color_hex: '#D32F2F',
              grams: 200,
              movements: 3,
            },
          ],
        },
      }),
    );

    await renderPage();

    expect(await screen.findByTestId('filaments-chart')).toBeTruthy();
    expect(screen.getByText('Negro Furia')).toBeTruthy();
    expect(screen.getByText('Rojo Carmín')).toBeTruthy();
  });

  it('R12 shows an error state and retries the same range', async () => {
    vi.mocked(api.fetchReportsOverview).mockRejectedValue(new Error('boom'));
    await renderPage();

    expect(await screen.findByText('No se pudo cargar el reporte.')).toBeTruthy();
    await userEvent.setup().click(screen.getByRole('button', { name: 'Reintentar' }));
    await waitFor(() => expect(api.fetchReportsOverview).toHaveBeenCalledTimes(2));

    const { from, to } = defaultRange();
    expect(api.fetchReportsOverview).toHaveBeenLastCalledWith({
      date_from: from,
      date_to: to,
      granularity: 'day',
    });
  });

  it('R13 renders an explicit empty state for an empty range', async () => {
    vi.mocked(api.fetchReportsOverview).mockResolvedValue(
      overview({
        kpis: {
          orders: 0,
          revenue: 0,
          average_ticket: 0,
          cancelled_orders: 0,
          cancellation_rate: 0,
        },
        series: [],
        by_category: [
          { category: 'print', orders: 0, revenue: 0 },
          { category: 'product', orders: 0, revenue: 0 },
        ],
        by_status: [],
        production: { delivered_orders: 0, average_cycle_days: 0 },
        top_customers: [],
        top_products: [],
        materials: { total_grams: 0, by_filament: [] },
        financial: {
          current: {
            revenue: 0,
            cost: 0,
            gross_profit: 0,
            margin_pct: 0,
            average_ticket: 0,
            cohort_orders: 0,
            delivered_orders: 0,
            unbudgeted_delivered: 0,
          },
          previous: {
            revenue: 0,
            cost: 0,
            gross_profit: 0,
            margin_pct: 0,
            average_ticket: 0,
            cohort_orders: 0,
            delivered_orders: 0,
            unbudgeted_delivered: 0,
          },
          growth: {
            gross_profit_pct: null,
            average_ticket_pct: null,
            delivered_orders_pct: null,
          },
          previous_range: { date_from: '2026-09-17', date_to: '2026-10-16' },
        },
      }),
    );

    await renderPage();

    expect(await screen.findByText('Sin datos en este rango')).toBeTruthy();
    expect(screen.getByText('Sin movimientos financieros en este rango')).toBeTruthy();
    expect(screen.getByText('0.0%')).toBeTruthy();
    expect(screen.queryByText('No se pudo cargar el reporte.')).toBeNull();
    expect(screen.getAllByText('0').length).toBeGreaterThan(0);
    expect(screen.getAllByTestId(/^growth-/)).toHaveLength(3);
    expect(screen.getAllByTestId(/^growth-/).every((node) => node.textContent === '—')).toBe(true);
  });

  it('R14 drives a new request from presets, custom dates and granularity', async () => {
    const user = userEvent.setup();
    await renderPage();

    await waitFor(() => expect(api.fetchReportsOverview).toHaveBeenCalledTimes(1));

    vi.mocked(api.fetchReportsOverview).mockResolvedValue(
      overview({
        kpis: {
          orders: 4,
          revenue: 9876,
          average_ticket: 2469,
          cancelled_orders: 0,
          cancellation_rate: 0,
        },
      }),
    );

    await user.click(screen.getByRole('button', { name: 'Este mes' }));
    const today = utcToday();
    const monthStart = isoDate(
      new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), 1)),
    );
    await waitFor(() =>
      expect(api.fetchReportsOverview).toHaveBeenLastCalledWith({
        date_from: monthStart,
        date_to: isoDate(today),
        granularity: 'day',
      }),
    );
    expect(await screen.findByText('$9.876')).toBeTruthy();

    fireEvent.change(screen.getByLabelText('Desde'), {
      target: { value: '2026-10-05' },
    });
    fireEvent.change(screen.getByLabelText('Hasta'), {
      target: { value: '2026-10-10' },
    });
    await waitFor(() =>
      expect(api.fetchReportsOverview).toHaveBeenLastCalledWith({
        date_from: '2026-10-05',
        date_to: '2026-10-10',
        granularity: 'day',
      }),
    );

    await user.click(screen.getByRole('button', { name: 'Mes' }));
    await waitFor(() =>
      expect(api.fetchReportsOverview).toHaveBeenLastCalledWith({
        date_from: '2026-10-05',
        date_to: '2026-10-10',
        granularity: 'month',
      }),
    );
  });

  it('R15 rejects an inverted range without issuing a request or export', async () => {
    await renderPage();
    await waitFor(() => expect(api.fetchReportsOverview).toHaveBeenCalledTimes(1));

    const currentTo = (screen.getByLabelText('Hasta') as HTMLInputElement).value;
    fireEvent.change(screen.getByLabelText('Desde'), {
      target: { value: addDaysIso(currentTo, 1) },
    });

    expect(
      await screen.findByText('La fecha inicial no puede ser posterior a la fecha final.'),
    ).toBeTruthy();
    expect(api.fetchReportsOverview).toHaveBeenCalledTimes(1);

    const exportButton = screen.getByRole('button', { name: 'Exportar CSV' });
    expect((exportButton as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(exportButton);
    expect(api.downloadReportsCsv).not.toHaveBeenCalled();
  });

  it('R16 downloads the CSV with the server filename and surfaces export errors', async () => {
    const user = userEvent.setup();
    const createObjectURL = vi.fn(() => 'blob:report');
    const revokeObjectURL = vi.fn();
    Object.defineProperty(URL, 'createObjectURL', { value: createObjectURL, writable: true });
    Object.defineProperty(URL, 'revokeObjectURL', { value: revokeObjectURL, writable: true });
    let downloaded = '';
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      downloaded = this.download;
    });

    await renderPage();
    await waitFor(() => expect(api.fetchReportsOverview).toHaveBeenCalledTimes(1));

    await user.click(screen.getByRole('button', { name: 'Exportar CSV' }));

    const { from, to } = defaultRange();
    await waitFor(() =>
      expect(api.downloadReportsCsv).toHaveBeenCalledWith({
        date_from: from,
        date_to: to,
        granularity: 'day',
      }),
    );
    expect(createObjectURL).toHaveBeenCalled();
    expect(downloaded).toBe('reporte_test.csv');
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:report');

    vi.mocked(api.downloadReportsCsv).mockRejectedValue(new Error('fallo export'));
    await user.click(screen.getByRole('button', { name: 'Exportar CSV' }));
    expect(await screen.findByText('fallo export')).toBeTruthy();
  });

  it('R30/R31 renders financial values and growth badges only on the three metrics', async () => {
    await renderPage();

    expect(await screen.findByText('Progreso financiero')).toBeTruthy();
    const section = screen.getByTestId('financial-section');
    expect(section.textContent).toContain('Ingresos');
    expect(section.textContent).toContain('Costos');
    expect(section.textContent).toContain('Ganancia bruta');
    expect(section.textContent).toContain('Margen %');
    expect(section.textContent).toContain('33.3%');
    expect(section.textContent).toContain('Ticket promedio');
    expect(section.textContent).toContain('Pedidos entregados');
    expect(section.textContent).toContain('Sin presupuesto');

    expect(screen.getByTestId('growth-gross_profit').textContent).toBe('+33.3%');
    expect(screen.getByTestId('growth-average_ticket').textContent).toBe('+20.0%');
    expect(screen.getByTestId('growth-delivered_orders').textContent).toBe('+100.0%');
    expect(screen.getAllByTestId(/^growth-/)).toHaveLength(3);
    expect(api.fetchReportsOverview).toHaveBeenCalledTimes(1);
  });

  it('R31 renders a dash for null growth and never renders NaN or Infinity', async () => {
    vi.mocked(api.fetchReportsOverview).mockResolvedValue(
      overview({
        financial: {
          ...overview().financial,
          growth: {
            gross_profit_pct: null,
            average_ticket_pct: -12.5,
            delivered_orders_pct: null,
          },
        },
      }),
    );

    await renderPage();

    expect(await screen.findByText('Progreso financiero')).toBeTruthy();
    expect(screen.getByTestId('growth-gross_profit').textContent).toBe('—');
    expect(screen.getByTestId('growth-average_ticket').textContent).toBe('-12.5%');
    expect(screen.getByTestId('growth-delivered_orders').textContent).toBe('—');
    expect(screen.queryByText(/NaN|Infinity/)).toBeNull();
  });

  it('R30/R32 updates the financial section from the next range response', async () => {
    const user = userEvent.setup();
    await renderPage();
    await waitFor(() => expect(api.fetchReportsOverview).toHaveBeenCalledTimes(1));

    vi.mocked(api.fetchReportsOverview).mockResolvedValue(
      overview({
        financial: {
          current: {
            revenue: 50,
            cost: 20,
            gross_profit: 30,
            margin_pct: 60,
            average_ticket: 50,
            cohort_orders: 1,
            delivered_orders: 1,
            unbudgeted_delivered: 0,
          },
          previous: {
            revenue: 10,
            cost: 5,
            gross_profit: 5,
            margin_pct: 50,
            average_ticket: 10,
            cohort_orders: 1,
            delivered_orders: 1,
            unbudgeted_delivered: 0,
          },
          growth: {
            gross_profit_pct: 500,
            average_ticket_pct: 400,
            delivered_orders_pct: 0,
          },
          previous_range: { date_from: '2026-09-17', date_to: '2026-10-16' },
        },
      }),
    );

    await user.click(screen.getByRole('button', { name: 'Mes' }));

    await waitFor(() =>
      expect(screen.getByTestId('growth-gross_profit').textContent).toBe('+500.0%'),
    );
    expect(api.fetchReportsOverview).toHaveBeenCalledTimes(2);
  });
});
