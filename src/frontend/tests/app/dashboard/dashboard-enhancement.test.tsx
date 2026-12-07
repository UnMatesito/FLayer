import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@mui/material/styles';
import { buildTheme } from '@/app/theme';
import { DashboardFeedbackProvider } from '@/app/dashboard/feedback';
import type { DashboardSummary, LowStockResponse, Order, OrderDetail, Product } from '@/app/api';
import * as api from '@/app/api';

const { push } = vi.hoisted(() => ({ push: vi.fn() }));

vi.mock('next/navigation', () => ({
  usePathname: () => '/dashboard',
  useRouter: () => ({ push }),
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
    fetchLowStock: vi.fn(),
    fetchDashboardSummary: vi.fn(),
    fetchAllOrders: vi.fn(),
    fetchOrderDetail: vi.fn(),
    updateOrderPayment: vi.fn(),
    fetchProducts: vi.fn(),
    createProduct: vi.fn(),
    updateProduct: vi.fn(),
    deleteProduct: vi.fn(),
  };
});

function lowStock(overrides: Partial<LowStockResponse> = {}): LowStockResponse {
  return {
    filaments: [],
    supplies: [],
    products: [],
    items: [],
    ...overrides,
  };
}

function summary(overrides: Partial<DashboardSummary> = {}): DashboardSummary {
  return {
    as_of: '2026-09-10T00:00:00Z',
    kpis: {
      orders_month: 0,
      revenue_month: 0,
      pending_orders: 0,
      printing_orders: 0,
      budgeted_value_quoting: 0,
      low_stock_filaments: 0,
      low_stock_supplies: 0,
      low_stock_products: 0,
      printers_active: 0,
      maintenance_month: 0,
    },
    activity: Array.from({ length: 14 }, (_, index) => ({ date: `2026-09-${String(index + 1).padStart(2, '0')}`, orders: 0, revenue: 0 })),
    recent_orders: [],
    low_stock: lowStock(),
    printers: [],
    ...overrides,
  };
}

function product(overrides: Partial<Product>): Product {
  return {
    id: 'product-1',
    user_id: 'user-1',
    name: 'Producto 1',
    description: 'Pieza',
    price: 10,
    stock_quantity: 2,
    image_url: null,
    is_active: true,
    created_at: '2026-09-10T00:00:00Z',
    updated_at: '2026-09-10T00:00:00Z',
    ...overrides,
  };
}

function renderWithApp(ui: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const view = render(
    <QueryClientProvider client={client}>
      <ThemeProvider theme={buildTheme(null)}>
        <DashboardFeedbackProvider>
          {ui}
        </DashboardFeedbackProvider>
      </ThemeProvider>
    </QueryClientProvider>,
  );
  return { ...view, client };
}

describe('dashboard low-stock states', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('R10/R11 shows a closeable product low-stock popup and persistent Productos badge', async () => {
    vi.mocked(api.fetchLowStock).mockResolvedValue(lowStock({
      products: [{ id: 'product-low', name: 'Kit sin stock', stock_quantity: 0, threshold: 1 }],
      items: [{ id: 'product-low', type: 'product', label: 'Kit sin stock', current_stock: 0, threshold: 1, unit: 'uds.', href: '/dashboard/products/product-low' }],
    }));
    const { default: DashboardLayout } = await import('@/app/dashboard/layout');

    renderWithApp(<DashboardLayout><div>Contenido</div></DashboardLayout>);

    expect(await screen.findByText('Stock bajo: Kit sin stock.')).toBeTruthy();
    expect(screen.getAllByText('Productos').length).toBeGreaterThan(0);
    expect(screen.getAllByText('1').length).toBeGreaterThan(0);
  });

  it('R12 hides alarming stock badges and shows normal-stock copy when dashboard data has no low stock', async () => {
    vi.mocked(api.fetchDashboardSummary).mockResolvedValue(summary());
    const { default: DashboardPage } = await import('@/app/dashboard/page');

    renderWithApp(<DashboardPage />);

    expect(await screen.findByText('Stock normal: todo por encima del mínimo.')).toBeTruthy();
    expect(screen.queryByText(/Stock bajo:/)).toBeNull();
  });
});

describe('Closed orders in the dashboard', () => {
  it('labels recent closed orders', async () => {
    vi.mocked(api.fetchDashboardSummary).mockResolvedValue(summary({
      recent_orders: [{
        id: 'closed-order', short_id: 'closed', customer_name: 'Cliente cerrado',
        work_type: 'product', status: 'closed', final_value: 100, created_at: '2026-11-22T10:00:00Z',
      }],
    }));
    const { default: DashboardPage } = await import('@/app/dashboard/page');
    renderWithApp(<DashboardPage />);
    expect(await screen.findByText('Cliente cerrado')).toBeTruthy();
    expect(screen.getByText('Cerrado')).toBeTruthy();
  });

  it('filters closed rows and has no inline transition from delivered', async () => {
    const user = userEvent.setup();
    const base: Order = {
      id: 'closed-order', customer_id: 'customer-1', customer_name: 'Cliente cerrado',
      work_type: 'product', description: 'Pedido de prueba', files: null, status: 'closed',
      client_notified: false, order_category: 'product', needs_3d_printing: false,
      needs_3d_modelling: false, type_of_delivery: 'Presencial acordado',
      created_at: '2026-11-22T10:00:00Z', updated_at: '2026-11-22T10:00:00Z',
    };
    vi.mocked(api.fetchAllOrders).mockResolvedValue([
      base,
      { ...base, id: 'delivered-order', customer_name: 'Cliente entregado', status: 'delivered' },
    ]);
    const { default: OrdersTable } = await import('@/components/OrdersTable');
    renderWithApp(<OrdersTable />);
    expect(await screen.findByText('Cliente entregado')).toBeTruthy();
    expect(screen.queryByTitle('Cambiar estado')).toBeNull();
    await user.click(screen.getByRole('combobox', { name: 'Estado' }));
    await user.click(screen.getByRole('option', { name: 'Cerrado' }));
    expect(screen.getByText('Cliente cerrado')).toBeTruthy();
    expect(screen.queryByText('Cliente entregado')).toBeNull();
  });
});

describe('products filters and drawer context', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.fetchLowStock).mockResolvedValue(lowStock());
    vi.mocked(api.createProduct).mockResolvedValue(product({ id: 'created', name: 'Creado' }));
  });

  it('R14 filters update counts and filtered empty state for Productos', async () => {
    const user = userEvent.setup();
    vi.mocked(api.fetchProducts).mockResolvedValue([
      product({ id: 'alpha', name: 'Alpha', stock_quantity: 2 }),
      product({ id: 'beta', name: 'Beta', stock_quantity: 0 }),
    ]);
    const { default: ProductsPage } = await import('@/app/dashboard/products/page');

    renderWithApp(<ProductsPage />);

    expect(await screen.findByText(/2 resultados · 1 stock bajo/)).toBeTruthy();

    await user.type(screen.getByLabelText('Buscar producto'), 'zzz');

    expect(screen.getByText(/0 resultados · 1 stock bajo/)).toBeTruthy();
    expect(screen.getByText('Productos no tiene resultados con los filtros activos.')).toBeTruthy();
  });

  it('R23/R24 opens and closes the product drawer without clearing active filters', async () => {
    const user = userEvent.setup();
    vi.mocked(api.fetchProducts).mockResolvedValue([
      product({ id: 'alpha', name: 'Alpha', stock_quantity: 2 }),
      product({ id: 'beta', name: 'Beta', stock_quantity: 2 }),
    ]);
    const { default: ProductsPage } = await import('@/app/dashboard/products/page');

    renderWithApp(<ProductsPage />);
    await screen.findByText(/2 resultados/);

    await user.type(screen.getByLabelText('Buscar producto'), 'Alpha');
    expect(screen.getByText(/1 resultados/)).toBeTruthy();

    await user.click(screen.getByRole('button', { name: 'Agregar producto' }));
    expect(screen.getByText('La lista queda visible detrás del panel.')).toBeTruthy();
    expect((screen.getByLabelText('Buscar producto') as HTMLInputElement).value).toBe('Alpha');

    await user.click(screen.getByRole('button', { name: 'Cancelar' }));
    expect((screen.getByLabelText('Buscar producto') as HTMLInputElement).value).toBe('Alpha');
    expect(screen.getByText(/1 resultados/)).toBeTruthy();
  });
});

function paymentOrder(id: string, category: 'print' | 'product', status = 'delivered'): OrderDetail {
  return {
    id, status, order_category: category, work_type: category === 'product' ? 'product' : 'impresion_3d',
    customer_id: id + '-customer', customer_name: 'Cliente ' + id, customer_email: 'cliente@example.com',
    quote_notes: null, payment_agreement: null,
    description: 'Pedido de prueba', files: null, client_notified: false,
    needs_3d_printing: category === 'print', needs_3d_modelling: false, type_of_delivery: 'Presencial acordado',
    created_at: '2026-11-22T10:00:00Z', updated_at: '2026-11-22T10:00:00Z',
    paid_amount: 20, total_amount: 100, currency: 'ARS', payment_percentage: 20,
    outstanding_amount: 80, overpaid_amount: 0, is_paid_in_full: false,
  };
}

async function renderPaymentRows(surface: 'orders' | 'dashboard', orders: OrderDetail[]) {
  vi.mocked(api.fetchAllOrders).mockResolvedValue(orders);
  vi.mocked(api.fetchDashboardSummary).mockResolvedValue(summary({
    recent_orders: orders.map(order => ({ ...order, short_id: order.id.slice(0, 8), final_value: 100 })),
  }));
  const Page = surface === 'orders'
    ? (await import('@/components/OrdersTable')).default
    : (await import('@/app/dashboard/page')).default;
  return renderWithApp(<Page />);
}

describe('Quick payment editor', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it.each(['orders', 'dashboard'] as const)(
    'hides the payment action for new orders on the %s surface',
    async (surface) => {
      const newPrint = paymentOrder('newprint', 'print', 'new');
      const newProduct = paymentOrder('newprod1', 'product', 'new');
      const quoting = paymentOrder('quoting1', 'print', 'quoting');
      await renderPaymentRows(surface, [newPrint, newProduct, quoting]);

      expect(await screen.findByRole('button', { name: /Registrar pago.*quoting1/ })).toBeTruthy();
      for (const order of [newPrint, newProduct]) {
        expect(screen.getByText(order.customer_name)).toBeTruthy();
        expect(screen.queryByRole('button', { name: new RegExp(`pago.*${order.id}`) })).toBeNull();
      }
      expect(api.fetchOrderDetail).not.toHaveBeenCalled();
    },
  );

  it.each(['orders', 'dashboard'] as const)(
    'opens with pointer or keyboard and saves each selected order on the %s surface',
    async (surface) => {
      const user = userEvent.setup();
      const print = {
        ...paymentOrder('print001', 'print'),
        paid_amount: 0, total_amount: 125, payment_percentage: 0, outstanding_amount: 125,
      };
      const product = paymentOrder('prod0001', 'product');
      const details = new Map([[print.id, print], [product.id, product]]);
      vi.mocked(api.fetchOrderDetail).mockImplementation(async id => details.get(id)!);
      vi.mocked(api.updateOrderPayment).mockImplementation(async (id, payment) => {
        const current = details.get(id)!;
        const percentage = Number(((payment.paid_amount * 100) / current.total_amount!).toFixed(2));
        const order = { ...current, ...payment, payment_percentage: percentage };
        details.set(id, order);
        return order;
      });
      const { client } = await renderPaymentRows(surface, [print, product]);

      const printTrigger = await screen.findByRole('button', { name: /Registrar pago.*print001/ });
      expect(api.fetchOrderDetail).not.toHaveBeenCalled();
      printTrigger.focus();
      await user.keyboard('{Enter}');
      let editor = await screen.findByRole('dialog', { name: 'Pago del pedido' });
      let amount = await within(editor).findByRole<HTMLInputElement>('textbox', { name: 'Importe pagado' });
      expect(amount.value).toBe('0');
      const meter = within(editor).getByRole('meter', { name: 'Porcentaje pagado' });
      expect(meter.getAttribute('aria-valuenow')).toBe('0');
      expect(meter.textContent).toBe('0%');
      expect(api.fetchOrderDetail).toHaveBeenCalledExactlyOnceWith(print.id);
      await user.clear(amount);
      await user.type(amount, '35,25');
      await user.click(within(editor).getByRole('button', { name: 'Guardar pago' }));
      expect(await within(editor).findByText('28,2%')).toBeTruthy();
      expect(meter.getAttribute('aria-valuenow')).toBe('28.2');
      expect(await screen.findByText('Pago guardado')).toBeTruthy();
      expect(within(editor).queryByRole('button', { name: 'Cerrar pedido' })).toBeNull();
      expect(api.updateOrderPayment).toHaveBeenCalledExactlyOnceWith(print.id, { paid_amount: 35.25, currency: 'ARS' });
      expect(client.getQueryData<OrderDetail>(['order', print.id])?.paid_amount).toBe(35.25);
      within(editor).getByRole('button', { name: 'Cerrar' }).focus();
      await user.keyboard('{Escape}');
      await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
      expect(document.activeElement).toBe(printTrigger);

      await user.click(screen.getByRole('button', { name: /Registrar pago.*prod0001/ }));
      editor = await screen.findByRole('dialog', { name: 'Pago del pedido' });
      amount = await within(editor).findByRole<HTMLInputElement>('textbox', { name: 'Importe pagado' });
      expect(amount.value).toBe('20');
      await user.clear(amount);
      await user.type(amount, '45');
      await user.click(within(editor).getByRole('button', { name: 'Guardar pago' }));
      expect(await within(editor).findByText('45%')).toBeTruthy();
      expect(api.updateOrderPayment).toHaveBeenLastCalledWith(product.id, { paid_amount: 45, currency: 'ARS' });
      expect(push).not.toHaveBeenCalled();
      await user.click(within(editor).getByRole('button', { name: 'Cerrar' }));
      await user.click(await screen.findByText(print.customer_name));
      expect(push).toHaveBeenCalledExactlyOnceWith('/dashboard/orders/print001');
    },
  );

  it('handles loading, retry and a warm reopen for a read-only order', async () => {
    const user = userEvent.setup();
    const order = paymentOrder('closed01', 'product', 'closed');
    let rejectDetail!: (error: Error) => void;
    vi.mocked(api.fetchOrderDetail).mockImplementationOnce(() => new Promise((_resolve, reject) => {
      rejectDetail = reject;
    })).mockResolvedValue(order);
    await renderPaymentRows('orders', [order]);
    const trigger = await screen.findByRole('button', { name: /Ver pago.*closed01/ });
    await user.click(trigger);
    let editor = await screen.findByRole('dialog');
    expect(await within(editor).findByRole('progressbar', { name: 'Cargando pago' })).toBeTruthy();
    expect(within(editor).queryByRole('button', { name: 'Guardar pago' })).toBeNull();
    rejectDetail(new Error('No se pudo consultar el pago'));
    expect(await within(editor).findByRole('alert')).toBeTruthy();
    await user.click(within(editor).getByRole('button', { name: 'Reintentar' }));
    expect(await within(editor).findByText('20 ARS')).toBeTruthy();
    expect(within(editor).queryByRole('textbox')).toBeNull();
    expect(within(editor).queryByRole('button', { name: 'Guardar pago' })).toBeNull();
    await user.click(within(editor).getByRole('button', { name: 'Cerrar' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());

    let resolveDetail!: (data: OrderDetail) => void;
    vi.mocked(api.fetchOrderDetail).mockImplementationOnce(() => new Promise(resolve => { resolveDetail = resolve; }));
    await user.click(trigger);
    editor = await screen.findByRole('dialog');
    expect(within(editor).getByRole('progressbar', { name: 'Cargando pago' })).toBeTruthy();
    expect(within(editor).queryByText('20 ARS')).toBeNull();
    resolveDetail({ ...order, paid_amount: 100, payment_percentage: 100 });
    expect(await within(editor).findByText('100 ARS')).toBeTruthy();
    const meter = within(editor).getByRole('meter', { name: 'Porcentaje pagado' });
    expect(meter.getAttribute('aria-valuenow')).toBe('100');
    expect(meter.textContent).toBe('100%');
    expect(api.fetchOrderDetail).toHaveBeenCalledTimes(3);
  });

  it('shows the unavailable total without a meter in the row payment dialog', async () => {
    const user = userEvent.setup();
    const order = {
      ...paymentOrder('print001', 'print', 'quoting'), total_amount: null, payment_percentage: null,
    };
    vi.mocked(api.fetchOrderDetail).mockResolvedValue(order);
    await renderPaymentRows('dashboard', [order]);
    await user.click(await screen.findByRole('button', { name: /Registrar pago.*print001/ }));
    const editor = await screen.findByRole('dialog');
    expect(await within(editor).findByText('Total final no disponible')).toBeTruthy();
    expect(within(editor).queryByRole('meter', { name: 'Porcentaje pagado' })).toBeNull();
    expect(within(editor).queryByRole('progressbar', { hidden: true })).toBeNull();
  });

  it('keeps the draft on validation and write failures and refreshes a stale currency', async () => {
    const user = userEvent.setup();
    const order = paymentOrder('print001', 'print');
    vi.mocked(api.fetchOrderDetail).mockResolvedValue(order);
    await renderPaymentRows('dashboard', [order]);
    await user.click(await screen.findByRole('button', { name: /Registrar pago.*print001/ }));
    const editor = await screen.findByRole('dialog');
    const input = await within(editor).findByRole<HTMLInputElement>('textbox', { name: 'Importe pagado' });
    const save = within(editor).getByRole<HTMLButtonElement>('button', { name: 'Guardar pago' });
    await user.clear(input);
    await user.type(input, '99,999');
    await user.click(save);
    expect(within(editor).getByText(/hasta dos decimales/)).toBeTruthy();
    expect(input.value).toBe('99,999');
    expect(api.updateOrderPayment).not.toHaveBeenCalled();

    await user.clear(input);
    await user.type(input, '50');
    vi.mocked(api.updateOrderPayment).mockRejectedValueOnce(new Error('No se pudo guardar'));
    await user.click(save);
    expect(await within(editor).findByText('No se pudo guardar')).toBeTruthy();
    expect(input.value).toBe('50');

    vi.mocked(api.updateOrderPayment).mockRejectedValueOnce(new api.ApiResponseError('Cambió la moneda', 409));
    vi.mocked(api.fetchOrderDetail).mockResolvedValue({ ...order, currency: 'USD' });
    await user.click(save);
    expect(await within(editor).findByText('Cambió la moneda')).toBeTruthy();
    expect(within(editor).getByText('USD')).toBeTruthy();
    expect(input.value).toBe('50');
    expect(save.disabled).toBe(true);
    await user.type(input, '0');
    expect(save.disabled).toBe(false);
    expect(api.updateOrderPayment).toHaveBeenCalledTimes(2);
    expect(push).not.toHaveBeenCalled();
  });
});
