import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@mui/material/styles';
import { buildTheme } from '@/app/theme';
import type { OrderDetail, OrderStatusHistoryEntry } from '@/app/api';
import { OrderStatuses } from '@/utils/order';
import * as api from '@/app/api';

vi.mock('next/navigation', () => ({
  useParams: () => ({ id: 'ord-test-1' }),
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock('@/app/protected-route', () => ({
  default: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

vi.mock('@/app/auth-context', () => ({
  useAuth: () => ({
    user: { id: 'u1', email: 'a@b.com', name: 'T', business_name: null, primary_color: null, logo_url: null, currency: 'ARS' },
    loading: false,
    login: vi.fn(),
    verifyOtp: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  }),
}));

vi.mock('@/components/BudgetBreakdown', () => ({
  default: () => <div>Presupuesto cargado</div>,
}));

vi.mock('@/app/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/app/api')>();
  return {
    ...actual,
    fetchOrderDetail: vi.fn(),
    fetchBudget: vi.fn(),
    fetchPrinters: vi.fn(),
    fetchOrderStatusHistory: vi.fn(),
    updateOrderStatus: vi.fn(),
    updateOrderPayment: vi.fn(),
    downloadOrderAttachment: vi.fn(),
    updateQuoteNotes: vi.fn(),
    updatePaymentAgreement: vi.fn(),
    downloadBudgetPdf: vi.fn(),
  };
});

function buildOrder(overrides: Partial<OrderDetail>): OrderDetail {
  return {
    id: 'ord-test-1',
    customer_id: 'cust-1',
    customer_name: 'Cliente Test',
    customer_email: 'test@example.com',
    quote_notes: null,
    payment_agreement: null,
    work_type: 'impresion_3d',
    description: 'Pieza de prueba',
    files: null,
    status: OrderStatuses.NEW,
    client_notified: false,
    order_category: 'print',
    needs_3d_printing: true,
    needs_3d_modelling: false,
    dimensions: null,
    type_of_delivery: 'Presencial acordado',
    delivery_embalaje: null,
    delivery_precio_envio: null,
    filament_id: null,
    grams_estimated: null,
    fixed_product_id: null,
    line_items: null,
    total: null,
    paid_amount: 0,
    currency: 'ARS',
    total_amount: null,
    payment_percentage: null,
    outstanding_amount: null,
    overpaid_amount: null,
    is_paid_in_full: false,
    has_budget: false,
    created_at: '2026-09-01T10:00:00Z',
    updated_at: '2026-09-01T10:00:00Z',
    ...overrides,
  };
}

async function renderPage(orderOverrides: Partial<OrderDetail> = {}, history: OrderStatusHistoryEntry[] = []) {
  const api = vi.mocked(await import('@/app/api'));
  const order = buildOrder(orderOverrides);
  vi.mocked(api.fetchOrderDetail).mockResolvedValue(order);
  if (order.status === OrderStatuses.QUOTING && order.has_budget) {
    vi.mocked(api.fetchBudget).mockResolvedValue({ id: 'budget-1' } as any);
  } else {
    vi.mocked(api.fetchBudget).mockRejectedValue(new Error('no budget'));
  }
  vi.mocked(api.fetchPrinters).mockResolvedValue([
    {
      id: 'printer-1',
      user_id: 'u1',
      name: 'Bambu A1',
      brand: null,
      model: null,
      nozzle_sizes: [],
      power_watts: null,
      lifespan_hours: null,
      spare_parts_cost: null,
      image_url: null,
      notes: null,
      is_active: true,
      created_at: '2026-09-01T10:00:00Z',
      updated_at: '2026-09-01T10:00:00Z',
    },
  ]);
  vi.mocked(api.updateOrderStatus).mockResolvedValue({ id: order.id, status: order.status });
  vi.mocked(api.updateQuoteNotes).mockResolvedValue(order);
  vi.mocked(api.updatePaymentAgreement).mockResolvedValue(order);
  vi.mocked(api.downloadBudgetPdf).mockResolvedValue({ blob: new Blob(['pdf']), filename: 'Presupuesto_test_v1.pdf' });
  vi.mocked(api.fetchOrderStatusHistory).mockResolvedValue(history);

  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const { default: OrderDetailPage } = await import('@/app/dashboard/orders/[id]/page');
  return render(
    <QueryClientProvider client={client}>
      <ThemeProvider theme={buildTheme(null)}>
        <OrderDetailPage />
      </ThemeProvider>
    </QueryClientProvider>,
  );
}

describe('OrderDetailPage R18/R19 delivery-cost button visibility', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('R18 button is visible when type_of_delivery is Delivery', async () => {
    await renderPage({ type_of_delivery: 'Delivery' });
    await waitFor(() => {
      expect(screen.getByText('Agregar costo de Entrega')).toBeTruthy();
    });
  });

  it('R19 button is absent when type_of_delivery is Presencial acordado', async () => {
    await renderPage({ type_of_delivery: 'Presencial acordado' });
    await waitFor(() => {
      expect(screen.queryByText('Agregar costo de Entrega')).toBeNull();
    });
  });

  it('R13 opens printer modal for printing and submits selected printer', async () => {
    const user = userEvent.setup();
    await renderPage({ status: OrderStatuses.QUOTING, has_budget: true });

    await user.click(await screen.findByRole('button', { name: 'Iniciar impresión' }));
    expect(await screen.findByText('Seleccionar impresora')).toBeTruthy();

    await user.click(screen.getByRole('combobox', { name: 'Impresora' }));
    await user.click(screen.getByRole('option', { name: 'Bambu A1' }));
    await user.click(screen.getByRole('button', { name: 'Iniciar impresión' }));

    await waitFor(() => expect(api.updateOrderStatus).toHaveBeenCalled());
    expect(vi.mocked(api.updateOrderStatus).mock.calls[0]).toEqual([
      'ord-test-1',
      OrderStatuses.PRINTING,
      undefined,
      undefined,
      'printer-1',
    ]);
  });
});

describe('Budget export and customer-facing order text', () => {
  it('shows export according to category and status', async () => {
    const product = await renderPage({ order_category: 'product', work_type: 'impresion_3d', status: OrderStatuses.NEW });
    expect(await screen.findByRole('button', { name: 'Exportar PDF' })).toBeTruthy();
    product.unmount();
    const hidden = await renderPage({ order_category: 'print', work_type: 'product', status: OrderStatuses.NEW });
    await screen.findByRole('heading', { name: 'Pedido' });
    expect(screen.queryByRole('button', { name: 'Exportar PDF' })).toBeNull();
    hidden.unmount();
    await renderPage({ order_category: 'print', status: OrderStatuses.QUOTING, has_budget: true });
    expect(await screen.findByRole('button', { name: 'Exportar PDF' })).toBeTruthy();
  });

  it('saves and clears order-specific notes and payment agreement', async () => {
    const user = userEvent.setup();
    await renderPage({ quote_notes: 'Original', payment_agreement: '25% al confirmar' });
    const notes = await screen.findByRole('textbox', { name: 'Notas adicionales' });
    expect((notes as HTMLTextAreaElement).value).toBe('Original');
    await user.clear(notes);
    await user.type(notes, 'Nueva nota');
    await user.click(screen.getByRole('button', { name: 'Guardar notas' }));
    await waitFor(() => expect(api.updateQuoteNotes).toHaveBeenCalledWith('ord-test-1', 'Nueva nota'));
    const agreement = screen.getByRole('textbox', { name: 'Condiciones de pago' });
    expect((agreement as HTMLTextAreaElement).value).toBe('25% al confirmar');
    await user.clear(agreement);
    await user.type(agreement, '50% al confirmar');
    await user.click(screen.getByRole('button', { name: 'Guardar condiciones' }));
    await waitFor(() => expect(api.updatePaymentAgreement).toHaveBeenCalledWith('ord-test-1', '50% al confirmar'));
    await user.click(screen.getAllByRole('button', { name: 'Limpiar' })[0]);
    await waitFor(() => expect(api.updateQuoteNotes).toHaveBeenLastCalledWith('ord-test-1', ''));
    await user.click(screen.getAllByRole('button', { name: 'Limpiar' })[1]);
    await waitFor(() => expect(api.updatePaymentAgreement).toHaveBeenCalledWith('ord-test-1', ''));
  });

  it('loads each order text value and reports save errors for both editors', async () => {
    const user = userEvent.setup();
    const first = await renderPage({ quote_notes: 'First order note', payment_agreement: 'First agreement' });
    expect((await screen.findByRole('textbox', { name: 'Notas adicionales' }) as HTMLTextAreaElement).value)
      .toBe('First order note');
    expect((screen.getByRole('textbox', { name: 'Condiciones de pago' }) as HTMLTextAreaElement).value)
      .toBe('First agreement');
    first.unmount();

    const second = await renderPage({ quote_notes: 'Second order note', payment_agreement: 'Second agreement' });
    const notes = await screen.findByRole('textbox', { name: 'Notas adicionales' });
    const agreement = screen.getByRole('textbox', { name: 'Condiciones de pago' });
    expect((notes as HTMLTextAreaElement).value).toBe('Second order note');
    expect((agreement as HTMLTextAreaElement).value).toBe('Second agreement');
    vi.mocked(api.updateQuoteNotes).mockRejectedValue(new Error('Falló guardar notas'));
    vi.mocked(api.updatePaymentAgreement).mockRejectedValue(new Error('Falló guardar condiciones'));
    await user.click(screen.getByRole('button', { name: 'Guardar notas' }));
    await user.click(screen.getByRole('button', { name: 'Guardar condiciones' }));
    expect(await screen.findByText('Falló guardar notas')).toBeTruthy();
    expect(await screen.findByText('Falló guardar condiciones')).toBeTruthy();
    second.unmount();
  });

  it('shows additional notes only for print orders while product payment and export remain available', async () => {
    const product = await renderPage({ order_category: 'product', status: OrderStatuses.NEW, quote_notes: 'Legacy note' });
    expect(await screen.findByRole('button', { name: 'Exportar PDF' })).toBeTruthy();
    expect(screen.queryByRole('textbox', { name: 'Notas adicionales' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Guardar notas' })).toBeNull();
    expect(screen.getByRole('textbox', { name: 'Condiciones de pago' })).toBeTruthy();
    product.unmount();

    await renderPage({ order_category: 'print', status: OrderStatuses.QUOTING, has_budget: true,
      quote_notes: 'Tres unidades\nColor azul' });
    const notes = await screen.findByRole('textbox', { name: 'Notas adicionales' });
    expect((notes as HTMLTextAreaElement).value).toBe('Tres unidades\nColor azul');
  });

  it('downloads the server filename and shows an error without downloading on failure', async () => {
    const user = userEvent.setup();
    const NativeURL = URL;
    const createObjectURL = vi.fn(() => 'blob:budget');
    const revokeObjectURL = vi.fn();
    class TestURL extends NativeURL {
      static createObjectURL = createObjectURL;
      static revokeObjectURL = revokeObjectURL;
    }
    vi.stubGlobal('URL', TestURL);
    const downloads: string[] = [];
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      downloads.push(this.download);
    });
    const page = await renderPage({ order_category: 'product', status: OrderStatuses.NEW });
    vi.mocked(api.downloadBudgetPdf).mockResolvedValue({ blob: new Blob(['pdf']), filename: 'Presupuesto_Biz_Cliente_v2.pdf' });
    await user.click(await screen.findByRole('button', { name: 'Exportar PDF' }));
    await waitFor(() => expect(click).toHaveBeenCalled());
    expect(createObjectURL).toHaveBeenCalled();
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:budget');
    expect(downloads).toEqual(['Presupuesto_Biz_Cliente_v2.pdf']);
    page.unmount();

    click.mockClear();
    const failedPage = await renderPage({ order_category: 'product', status: OrderStatuses.NEW });
    vi.mocked(api.downloadBudgetPdf).mockRejectedValue(new Error('No se pudo exportar'));
    await user.click(await screen.findByRole('button', { name: 'Exportar PDF' }));
    expect(await screen.findByText('No se pudo exportar')).toBeTruthy();
    expect(click).not.toHaveBeenCalled();
    failedPage.unmount();
    click.mockRestore();
    vi.unstubAllGlobals();
  });
});

describe('Order detail layout', () => {
  it('shows the retention notice only after production inputs were removed', async () => {
    const original = await renderPage({ status: OrderStatuses.CLOSED, production_inputs_removed_at: null });
    await screen.findByRole('heading', { name: 'Pedido' });
    expect(screen.queryByText(/archivos y datos técnicos de producción se eliminaron/)).toBeNull();
    expect(screen.getByRole('textbox', { name: 'Notas adicionales' })).toBeTruthy();
    expect(screen.getByRole('textbox', { name: 'Condiciones de pago' })).toBeTruthy();
    original.unmount();

    await renderPage({ status: OrderStatuses.CLOSED, production_inputs_removed_at: '2026-12-07T10:00:00Z',
      description: 'Pedido conservado', quote_notes: 'Nota guardada', payment_agreement: 'Acuerdo guardado' });
    expect(await screen.findByText(/archivos y datos técnicos de producción se eliminaron/)).toBeTruthy();
    expect(screen.getByText('Pedido conservado')).toBeTruthy();
    expect(screen.getByText('Nota guardada')).toBeTruthy();
    expect(screen.getByText('Acuerdo guardado')).toBeTruthy();
    expect(screen.queryByRole('textbox', { name: 'Notas adicionales' })).toBeNull();
    expect(screen.queryByRole('textbox', { name: 'Condiciones de pago' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Guardar notas' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Guardar condiciones' })).toBeNull();
  });

  it('groups attachments and uses their original indices for previews and downloads', async () => {
    URL.createObjectURL = vi.fn(() => 'blob:reference-preview');
    URL.revokeObjectURL = vi.fn();
    vi.mocked(api.downloadOrderAttachment).mockResolvedValue(new Blob(['image'], { type: 'image/png' }));
    await renderPage({
      files: [
        { kind: 'model', filename: 'pieza.stl', storage_key: 'a'.repeat(32) + '.stl' },
        { kind: 'reference_image', filename: 'foto.png', storage_key: 'b'.repeat(32) + '.png' },
        { kind: 'model', filename: 'soporte.3mf', storage_key: 'c'.repeat(32) + '.3mf' },
        { filename: 'archivo anterior', url: 'https://example.com/archivo' },
      ],
    });

    const attachments = await screen.findByRole('region', { name: 'Archivos' });
    const photos = within(attachments).getByRole('region', { name: 'Fotos de referencia' });
    const models = within(attachments).getByRole('region', { name: 'Modelos' });
    const other = within(attachments).getByRole('region', { name: 'Otros archivos' });
    expect(await within(photos).findByRole('img', { name: 'Referencia foto.png' })).toBeTruthy();
    expect(within(photos).getByRole('button', { name: 'Descargar foto.png' })).toBeTruthy();
    expect(within(other).getByText('https://example.com/archivo')).toBeTruthy();
    expect(api.downloadOrderAttachment).toHaveBeenCalledExactlyOnceWith('ord-test-1', 1);

    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    try {
      await userEvent.setup().click(within(models).getByRole('button', { name: 'Descargar soporte.3mf' }));
      await waitFor(() => expect(click).toHaveBeenCalledOnce());
      expect(api.downloadOrderAttachment).toHaveBeenLastCalledWith('ord-test-1', 2);
    } finally {
      click.mockRestore();
    }
  });
  it('shows pickup, deadline, referral and print model link without delivery costs', async () => {
    await renderPage({
      type_of_delivery: 'Lo paso a buscar', needed_by_date: '2026-12-15',
      referral_source: 'walk_in', model_link: 'https://example.com/model.stl',
    });
    const details = await screen.findByRole('region', { name: 'Detalles del pedido' });
    expect(within(details).getByText('Lo paso a buscar')).toBeTruthy();
    expect(within(details).getByText('2026-12-15')).toBeTruthy();
    expect(within(details).getByText('Pasé por el local')).toBeTruthy();
    expect(within(details).getByRole('link', { name: 'Abrir modelo' }).getAttribute('href')).toBe('https://example.com/model.stl');
    expect(within(details).queryByText('Agregar costo de Entrega')).toBeNull();
  });
  it('R56 displays every model link in saved order', async () => {
    const modelLinks = ['https://example.com/first', 'https://example.com/second'];
    await renderPage({ model_links: modelLinks, model_link: modelLinks[0] });
    const details = await screen.findByRole('region', { name: 'Detalles del pedido' });
    const links = within(details).getAllByRole('link', { name: /Abrir modelo/ });
    expect(links.map((link) => link.getAttribute('href'))).toEqual(modelLinks);
    expect(links.map((link) => link.getAttribute('target'))).toEqual(['_blank', '_blank']);
  });
  it('keeps payment, delivery and history together and places the budget in its own region', async () => {
    await renderPage({ status: OrderStatuses.QUOTING, has_budget: true, type_of_delivery: 'Delivery' }, [{
      id: 'history-1', order_id: 'ord-test-1', from_status: 'new', to_status: 'quoting',
      changed_by_user_id: 'u1', changed_by_name: 'Operador', created_at: '2026-11-22T10:00:00Z',
    }]);

    const details = await screen.findByRole('region', { name: 'Detalles del pedido' });
    expect(within(details).getByRole('textbox', { name: 'Importe pagado' })).toBeTruthy();
    expect(within(details).getByRole('heading', { name: 'Costo de Entrega' })).toBeTruthy();
    expect(await within(details).findByRole('heading', { name: 'Historial de Pedidos' })).toBeTruthy();
    const budget = screen.getByRole('region', { name: 'Presupuesto' });
    expect(details.parentElement).toBe(budget.parentElement);
    expect(details.nextElementSibling).toBe(budget);
    expect(within(budget).getByRole('button', { name: 'Editar presupuesto' })).toBeTruthy();
    expect(within(budget).getByText('Presupuesto cargado')).toBeTruthy();
  });

  it('uses a single content column for a product order', async () => {
    await renderPage({ order_category: 'product', work_type: 'product' });
    const details = await screen.findByRole('region', { name: 'Detalles del pedido' });
    expect(details.nextElementSibling).toBeNull();
    expect(screen.queryByRole('region', { name: 'Presupuesto' })).toBeNull();
  });
});

describe('Order payments', () => {
  beforeEach(() => vi.resetAllMocks());

  it.each([[0, '0%'], [37.25, '37,25%'], [100, '100%']] as const)(
    'displays the confirmed percentage %s in an accessible circular meter',
    async (percentage, formatted) => {
      await renderPage({
        status: OrderStatuses.DELIVERED,
        paid_amount: percentage,
        total_amount: 100,
        payment_percentage: percentage,
        is_paid_in_full: percentage === 100,
      });
      const meter = await screen.findByRole('meter', { name: 'Porcentaje pagado' });
      expect(meter.textContent).toBe(formatted);
      expect(meter.getAttribute('aria-valuemin')).toBe('0');
      expect(meter.getAttribute('aria-valuemax')).toBe('100');
      expect(meter.getAttribute('aria-valuenow')).toBe(String(percentage));
      expect(meter.getAttribute('aria-valuetext')).toBe(formatted);
      expect(meter.querySelector('[aria-hidden="true"]')).toBeTruthy();
    },
  );

  it.each(['print', 'product'] as const)('shows a read-only payment on a new %s order', async (category) => {
    await renderPage({
      order_category: category, work_type: category === 'product' ? 'product' : 'impresion_3d',
      status: OrderStatuses.NEW, paid_amount: 10,
    });
    expect(await screen.findByText('10 ARS')).toBeTruthy();
    expect(screen.queryByRole('textbox', { name: 'Importe pagado' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Guardar pago' })).toBeNull();
    expect(api.updateOrderPayment).not.toHaveBeenCalled();
  });

  it('records an advance on a quoting order before a budget exists', async () => {
    const user = userEvent.setup();
    const quoting = { status: OrderStatuses.QUOTING, has_budget: false };
    await renderPage(quoting);
    const amount = await screen.findByRole<HTMLInputElement>('textbox', { name: 'Importe pagado' });
    expect(screen.getByText('Total final no disponible')).toBeTruthy();
    expect(screen.queryByRole('meter', { name: 'Porcentaje pagado' })).toBeNull();
    const confirmed = buildOrder({ ...quoting, paid_amount: 40.25 });
    vi.mocked(api.updateOrderPayment).mockResolvedValue(confirmed);
    vi.mocked(api.fetchOrderDetail).mockResolvedValue(confirmed);
    await user.clear(amount);
    await user.type(amount, '40,25');
    const save = screen.getByRole<HTMLButtonElement>('button', { name: 'Guardar pago' });
    await user.click(save);
    await waitFor(() => expect(amount.value).toBe('40.25'));
    expect(api.updateOrderPayment).toHaveBeenCalledExactlyOnceWith('ord-test-1', { paid_amount: 40.25, currency: 'ARS' });
    expect(screen.getByText('Total final no disponible')).toBeTruthy();
    expect(screen.queryByRole('meter', { name: 'Porcentaje pagado' })).toBeNull();
    expect(save.disabled).toBe(true);
  });

  it.each(['print', 'product'] as const)('saves and closes a delivered %s order', async (category) => {
    const user = userEvent.setup();
    const base = {
      order_category: category,
      work_type: category === 'product' ? 'product' : 'impresion_3d',
      status: OrderStatuses.DELIVERED,
      paid_amount: 40,
      total_amount: 100,
      payment_percentage: 40,
      outstanding_amount: 60,
      overpaid_amount: 0,
    };
    await renderPage(base);
    const amount = await screen.findByRole<HTMLInputElement>('textbox', { name: 'Importe pagado' });
    const close = screen.getByRole<HTMLButtonElement>('button', { name: 'Cerrar pedido' });
    const payment = {
      id: 'ord-test-1', paid_amount: 110, currency: 'ARS' as const, total_amount: 100,
      payment_percentage: 100, outstanding_amount: 0, overpaid_amount: 10, is_paid_in_full: true,
    };
    expect(amount.value).toBe('40');
    const meter = screen.getByRole('meter', { name: 'Porcentaje pagado' });
    expect(meter.getAttribute('aria-valuenow')).toBe('40');
    expect(close.disabled).toBe(true);
    await user.clear(amount);
    await user.type(amount, '110,00');
    expect(close.disabled).toBe(true);
    let finishPayment!: (value: typeof payment) => void;
    vi.mocked(api.updateOrderPayment).mockImplementationOnce(() => new Promise((resolve) => {
      finishPayment = resolve;
    }));
    vi.mocked(api.fetchOrderDetail).mockResolvedValue(buildOrder({ ...base, ...payment }));
    const save = screen.getByRole<HTMLButtonElement>('button', { name: 'Guardar pago' });
    await user.click(save);
    await waitFor(() => expect(save.disabled).toBe(true));
    expect(close.disabled).toBe(true);
    expect(meter.getAttribute('aria-valuenow')).toBe('40');
    expect(api.updateOrderPayment).toHaveBeenCalledWith('ord-test-1', { paid_amount: 110, currency: 'ARS' });
    finishPayment(payment);
    await waitFor(() => expect(close.disabled).toBe(false));
    expect(meter.getAttribute('aria-valuenow')).toBe('100');
    expect(screen.getByText('Saldo a favor')).toBeTruthy();

    vi.mocked(api.fetchOrderDetail).mockResolvedValue(buildOrder({ ...base, ...payment, status: OrderStatuses.CLOSED }));
    vi.mocked(api.fetchOrderStatusHistory).mockResolvedValue([{
      id: 'history-1', order_id: 'ord-test-1', from_status: 'delivered', to_status: 'closed',
      changed_by_user_id: 'u1', changed_by_name: 'Operador', created_at: '2026-11-22T10:00:00Z',
    }]);
    await user.click(close);
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Cerrar pedido' })).toBeNull());
    expect(await screen.findByText('Historial de Pedidos')).toBeTruthy();
    expect(screen.getAllByText('Cerrado').length).toBeGreaterThan(1);
    expect(screen.queryByRole('textbox', { name: 'Importe pagado' })).toBeNull();
    expect(api.updateOrderStatus).toHaveBeenCalledWith('ord-test-1', 'closed', undefined, undefined, undefined);
  });

  it('keeps invalid drafts and never submits excess decimal places', async () => {
    const user = userEvent.setup();
    await renderPage({ status: OrderStatuses.QUOTING });
    expect(await screen.findByText('Total final no disponible')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Cerrar pedido' })).toBeNull();
    const amount = screen.getByRole<HTMLInputElement>('textbox', { name: 'Importe pagado' });
    await user.clear(amount);
    await user.type(amount, '99.999999999999999999');
    await user.click(screen.getByRole('button', { name: 'Guardar pago' }));
    expect(await screen.findByText(/hasta dos decimales/)).toBeTruthy();
    expect(amount.value).toBe('99.999999999999999999');
    expect(api.updateOrderPayment).not.toHaveBeenCalled();
  });

  it('blocks closure while a delivered order has no final total', async () => {
    await renderPage({ status: OrderStatuses.DELIVERED, paid_amount: 100 });
    const close = await screen.findByRole<HTMLButtonElement>('button', { name: 'Cerrar pedido' });
    expect(close.disabled).toBe(true);
    expect(screen.getByText('El pedido necesita un total final para poder cerrarse.')).toBeTruthy();
  });

  it('requires a fresh edit after the currency changes', async () => {
    const user = userEvent.setup();
    await renderPage({ status: OrderStatuses.QUOTING });
    const amount = await screen.findByRole<HTMLInputElement>('textbox', { name: 'Importe pagado' });
    const save = screen.getByRole<HTMLButtonElement>('button', { name: 'Guardar pago' });
    await user.clear(amount);
    await user.type(amount, '55');
    vi.mocked(api.updateOrderPayment).mockRejectedValueOnce(new api.ApiResponseError('Moneda actualizada', 409));
    vi.mocked(api.fetchOrderDetail).mockResolvedValue(buildOrder({ status: OrderStatuses.QUOTING, currency: 'USD' }));
    await user.click(save);
    expect(await screen.findByText('Moneda actualizada')).toBeTruthy();
    await waitFor(() => expect(screen.getByText('USD')).toBeTruthy());
    expect(save.disabled).toBe(true);
    expect(amount.value).toBe('55');
    await user.type(amount, '1');
    expect(save.disabled).toBe(false);
  });

  it('refreshes closure eligibility and keeps the conflict visible', async () => {
    const user = userEvent.setup();
    await renderPage({
      status: OrderStatuses.DELIVERED, paid_amount: 100, total_amount: 100,
      payment_percentage: 100, outstanding_amount: 0, overpaid_amount: 0, is_paid_in_full: true,
    });
    const close = await screen.findByRole<HTMLButtonElement>('button', { name: 'Cerrar pedido' });
    expect(close.disabled).toBe(false);
    vi.mocked(api.updateOrderStatus).mockRejectedValueOnce(new api.ApiResponseError('El pago cambió', 409));
    vi.mocked(api.fetchOrderDetail).mockResolvedValue(buildOrder({
      status: OrderStatuses.DELIVERED, paid_amount: 40, total_amount: 100,
      payment_percentage: 40, outstanding_amount: 60, overpaid_amount: 0, is_paid_in_full: false,
    }));
    await user.click(close);
    expect(await screen.findByText('El pago cambió')).toBeTruthy();
    expect(close.disabled).toBe(true);
  });
});
