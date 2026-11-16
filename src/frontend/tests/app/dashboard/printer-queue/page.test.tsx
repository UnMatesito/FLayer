import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@mui/material/styles';
import { buildTheme } from '@/app/theme';
import { DashboardFeedbackProvider } from '@/app/dashboard/feedback';
import type { PrinterQueueBoard, PrinterQueueItem } from '@/app/api';
import * as api from '@/app/api';

vi.mock('@/app/api', async (importOriginal) => {
  const actual = await importOriginal<typeof api>();
  return {
    ...actual,
    fetchPrinterQueue: vi.fn(),
    createQueueItem: vi.fn(),
    moveQueueItem: vi.fn(),
    updateQueueItemStatus: vi.fn(),
  };
});

function item(overrides: Partial<PrinterQueueItem>): PrinterQueueItem {
  return {
    id: 'item-1',
    printer_id: 'printer-1',
    source: 'manual',
    order_id: null,
    title: 'Manual 1',
    customer_name: null,
    order_description: null,
    notes: 'Nota',
    status: 'queued',
    created_at: '2026-09-25T10:00:00Z',
    updated_at: '2026-09-25T10:00:00Z',
    ...overrides,
  };
}

function board(overrides: Partial<PrinterQueueBoard> = {}): PrinterQueueBoard {
  return {
    printers: [
      {
        printer: { id: 'printer-1', name: 'Alpha', image_url: null },
        items: [
          item({ id: 'item-1', title: 'First job', printer_id: 'printer-1' }),
          item({ id: 'item-2', title: 'Second job', printer_id: 'printer-1', created_at: '2026-09-25T11:00:00Z' }),
        ],
      },
      {
        printer: { id: 'printer-2', name: 'Beta', image_url: null },
        items: [item({ id: 'item-3', title: 'Beta job', printer_id: 'printer-2' })],
      },
    ],
    ...overrides,
  };
}

async function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const Page = (await import('@/app/dashboard/printer-queue/page')).default;
  return render(
    <QueryClientProvider client={client}>
      <ThemeProvider theme={buildTheme(null)}>
        <DashboardFeedbackProvider>
          <Page />
        </DashboardFeedbackProvider>
      </ThemeProvider>
    </QueryClientProvider>,
  );
}

function renderedTitles(): string[] {
  return Array.from(document.querySelectorAll('article h4')).map((node) => node.textContent ?? '');
}

describe('printer queue page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    const storage: Record<string, string> = {};
    Object.defineProperty(window, 'localStorage', {
      value: {
        getItem: vi.fn((key: string) => storage[key] ?? null),
        setItem: vi.fn((key: string, value: string) => { storage[key] = value; }),
        removeItem: vi.fn((key: string) => { delete storage[key]; }),
        clear: vi.fn(() => {
          Object.keys(storage).forEach((key) => { delete storage[key]; });
        }),
      },
      configurable: true,
    });
    vi.mocked(api.fetchPrinterQueue).mockResolvedValue(board());
    vi.mocked(api.createQueueItem).mockResolvedValue(item({ id: 'created', title: 'Created' }));
    vi.mocked(api.moveQueueItem).mockResolvedValue(item({ id: 'item-1', printer_id: 'printer-2' }));
    vi.mocked(api.updateQueueItemStatus).mockResolvedValue(item({ id: 'item-1', status: 'done' }));
  });

  it('R11 defaults to saved active printer or first active printer', async () => {
    window.localStorage.setItem('flayer-printer-queue-selected-printer:v1', 'printer-2');

    await renderPage();

    expect(await screen.findByText('Beta job')).toBeTruthy();
    expect(screen.queryByText('First job')).toBeNull();
  });

  it('R11 renders selected-printer long cards with 2x3-dot grabbers', async () => {
    await renderPage();

    expect(await screen.findByText('First job')).toBeTruthy();
    expect(screen.getByText('Second job')).toBeTruthy();
    expect(screen.getAllByLabelText('Mover trabajo')).toHaveLength(2);
    expect(screen.getByText('01')).toBeTruthy();
    expect(screen.getByText('02')).toBeTruthy();
  });

  it('R11 lays cards out as a vertical list of long cards', async () => {
    await renderPage();
    await screen.findByText('First job');

    const list = screen.getByLabelText('Trabajos en cola');
    expect(list.className).toContain('flex-col');

    const cards = Array.from(document.querySelectorAll('article'));
    expect(cards).toHaveLength(2);
    for (const card of cards) {
      expect(card.className).toContain('min-h-[88px]');
      expect(card.className).toContain('items-center');
    }
  });

  it('R11 renders a 2x3 grid of six dots on each drag grabber', async () => {
    await renderPage();
    await screen.findByText('First job');

    const grabbers = screen.getAllByLabelText('Mover trabajo');
    for (const grabber of grabbers) {
      expect(grabber.className).toContain('grid-cols-2');
      expect(grabber.querySelectorAll('span')).toHaveLength(6);
    }
  });

  it('R11 shows order description, then notes, then a fallback per card', async () => {
    vi.mocked(api.fetchPrinterQueue).mockResolvedValue(board({
      printers: [
        {
          printer: { id: 'printer-1', name: 'Alpha', image_url: null },
          items: [
            item({ id: 'item-1', title: 'Order job', source: 'order', order_description: 'Resumen del pedido', notes: 'Notas de pedido' }),
            item({ id: 'item-2', title: 'Notes job', order_description: null, notes: 'Notas sueltas' }),
            item({ id: 'item-3', title: 'Bare job', order_description: null, notes: null }),
          ],
        },
      ],
    }));

    await renderPage();

    expect(await screen.findByText('Order job')).toBeTruthy();
    expect(screen.getByText('Resumen del pedido')).toBeTruthy();
    expect(screen.queryByText('Notas de pedido')).toBeNull();
    expect(screen.getByText('Notas sueltas')).toBeTruthy();
    expect(screen.getByText('Sin notas')).toBeTruthy();
  });

  it('R11 labels each card source as Pedido or Manual', async () => {
    vi.mocked(api.fetchPrinterQueue).mockResolvedValue(board({
      printers: [
        {
          printer: { id: 'printer-1', name: 'Alpha', image_url: null },
          items: [
            item({ id: 'item-1', title: 'Order job', source: 'order', order_id: 'order-1', customer_name: 'Ana' }),
            item({ id: 'item-2', title: 'Manual job', source: 'manual' }),
          ],
        },
      ],
    }));

    await renderPage();

    expect(await screen.findByText('Order job')).toBeTruthy();
    expect(screen.getByText('Pedido')).toBeTruthy();
    expect(screen.getByText('Manual')).toBeTruthy();
  });

  it('R12 animates cards for base, dragging, and drop-target states', async () => {
    await renderPage();
    await screen.findByText('First job');

    const cards = Array.from(document.querySelectorAll('article'));
    expect(cards[0].className).toContain('transition-all');
    expect(cards[0].className).toContain('duration-200');
    expect(cards[0].className).toContain('border-line');
    expect(cards[0].className).not.toContain('opacity-60');

    fireEvent.dragStart(screen.getAllByLabelText('Mover trabajo')[1]);
    expect(renderedTitles()).toContain('Second job');
    const dragging = Array.from(document.querySelectorAll('article'))
      .find((card) => card.textContent?.includes('Second job'));
    expect(dragging?.className).toContain('opacity-60');
    expect(dragging?.className).toContain('scale-[0.99]');

    const firstCard = screen.getByText('First job').closest('article');
    fireEvent.dragOver(firstCard!);
    expect(firstCard!.className).toContain('ring-2');
    expect(firstCard!.className).toContain('translate-y-[2px]');
  });

  it('R14 paginates selected-printer queue at 10 items by default', async () => {
    vi.mocked(api.fetchPrinterQueue).mockResolvedValue(board({
      printers: [
        {
          printer: { id: 'printer-1', name: 'Alpha', image_url: null },
          items: Array.from({ length: 12 }, (_, index) => item({
            id: `item-${index + 1}`,
            title: `Job ${index + 1}`,
            printer_id: 'printer-1',
            created_at: `2026-09-25T${String(index).padStart(2, '0')}:00:00Z`,
          })),
        },
      ],
    }));

    await renderPage();

    expect(await screen.findByText('Job 1')).toBeTruthy();
    expect(screen.getByText('Job 10')).toBeTruthy();
    expect(screen.queryByText('Job 11')).toBeNull();
    expect(screen.getByText('1–10 de 12')).toBeTruthy();
  });

  it('R14 paginates to the next page of the selected-printer queue', async () => {
    const user = userEvent.setup();
    vi.mocked(api.fetchPrinterQueue).mockResolvedValue(board({
      printers: [
        {
          printer: { id: 'printer-1', name: 'Alpha', image_url: null },
          items: Array.from({ length: 12 }, (_, index) => item({
            id: `item-${index + 1}`,
            title: `Job ${index + 1}`,
            printer_id: 'printer-1',
            created_at: `2026-09-25T${String(index).padStart(2, '0')}:00:00Z`,
          })),
        },
      ],
    }));

    await renderPage();
    await screen.findByText('Job 1');

    await user.click(screen.getByRole('button', { name: 'Go to next page' }));

    expect(await screen.findByText('Job 11')).toBeTruthy();
    expect(screen.getByText('Job 12')).toBeTruthy();
    expect(screen.queryByText('Job 1')).toBeNull();
    expect(screen.getByText('11–12 de 12')).toBeTruthy();
  });

  it('R14 applies saved drag order before pagination slices the visible items', async () => {
    vi.mocked(api.fetchPrinterQueue).mockResolvedValue(board({
      printers: [
        {
          printer: { id: 'printer-1', name: 'Alpha', image_url: null },
          items: Array.from({ length: 12 }, (_, index) => item({
            id: `item-${index + 1}`,
            title: `Job ${index + 1}`,
            printer_id: 'printer-1',
            created_at: `2026-09-25T${String(index).padStart(2, '0')}:00:00Z`,
          })),
        },
      ],
    }));
    window.localStorage.setItem('flayer-printer-queue-order:v1', JSON.stringify({
      'printer-1': ['item-12', 'item-11', ...Array.from({ length: 10 }, (_, index) => `item-${index + 1}`)],
    }));

    await renderPage();

    expect(await screen.findByText('Job 12')).toBeTruthy();
    expect(screen.getByText('Job 11')).toBeTruthy();
    expect(screen.getByText('Job 1')).toBeTruthy();
    expect(screen.getByText('Job 8')).toBeTruthy();
    expect(screen.queryByText('Job 9')).toBeNull();
    expect(screen.queryByText('Job 10')).toBeNull();
    expect(screen.getByText('1–10 de 12')).toBeTruthy();
  });

  it('R11/R13 empty selected-printer queue shows manual action only', async () => {
    vi.mocked(api.fetchPrinterQueue).mockResolvedValue(board({
      printers: [{ printer: { id: 'printer-1', name: 'Alpha', image_url: null }, items: [] }],
    }));

    await renderPage();

    expect(await screen.findByText('Esta impresora no tiene trabajos en cola.')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Agregar pedido' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Trabajo manual' })).toBeTruthy();
  });

  it('R4/R9/R12 rejects blank manual title and submits valid manual work', async () => {
    const user = userEvent.setup();
    await renderPage();
    await screen.findByText('First job');

    await user.click(screen.getByRole('button', { name: 'Trabajo manual' }));
    await user.click(screen.getByRole('button', { name: 'Agregar' }));
    expect(screen.getByText('El título es obligatorio.')).toBeTruthy();

    await user.type(screen.getByLabelText('Título'), 'Calibrar cama');
    await user.type(screen.getByLabelText('Notas'), 'Antes del pedido');
    await user.click(screen.getByRole('button', { name: 'Agregar' }));

    await waitFor(() => expect(api.createQueueItem).toHaveBeenCalled());
    expect(vi.mocked(api.createQueueItem).mock.calls[0][0]).toEqual({
      printer_id: 'printer-1',
      title: 'Calibrar cama',
      notes: 'Antes del pedido',
    });
  });

  it('R5 falls back to created_at order for items missing from saved memory', async () => {
    vi.mocked(api.fetchPrinterQueue).mockResolvedValue(board({
      printers: [
        {
          printer: { id: 'printer-1', name: 'Alpha', image_url: null },
          items: Array.from({ length: 4 }, (_, index) => item({
            id: `item-${index + 1}`,
            title: `Job ${index + 1}`,
            printer_id: 'printer-1',
            created_at: `2026-09-25T${String(index).padStart(2, '0')}:00:00Z`,
          })),
        },
      ],
    }));
    window.localStorage.setItem('flayer-printer-queue-order:v1', JSON.stringify({
      'printer-1': ['item-3'],
    }));

    await renderPage();

    expect(await screen.findByText('Job 3')).toBeTruthy();
    await waitFor(() => expect(renderedTitles()).toEqual(['Job 3', 'Job 1', 'Job 2', 'Job 4']));
  });

  it('R5/R12 drag reorder stores per-printer order and issues no backend mutation', async () => {
    await renderPage();
    await screen.findByText('First job');

    const grabbers = screen.getAllByLabelText('Mover trabajo');
    fireEvent.dragStart(grabbers[1]);
    const firstCard = screen.getByText('First job').closest('article');
    expect(firstCard).toBeTruthy();
    fireEvent.dragOver(firstCard!);
    fireEvent.drop(firstCard!);

    expect(window.localStorage.getItem('flayer-printer-queue-order:v1')).toContain('item-2');
    expect(window.localStorage.getItem('flayer-printer-queue-order:v1')).toContain('item-1');
    expect(api.moveQueueItem).not.toHaveBeenCalled();
    expect(api.updateQueueItemStatus).not.toHaveBeenCalled();
    expect(api.createQueueItem).not.toHaveBeenCalled();
  });

  it('R11 changing selected printer stores selection and shows that queue', async () => {
    const user = userEvent.setup();
    await renderPage();
    await screen.findByText('First job');

    await user.click(screen.getByLabelText('Impresora'));
    await user.click(screen.getByRole('option', { name: 'Beta' }));

    expect(await screen.findByText('Beta job')).toBeTruthy();
    expect(window.localStorage.getItem('flayer-printer-queue-selected-printer:v1')).toBe('printer-2');
  });

  it('R6/R7/R12 move, complete, and cancel actions call matching APIs', async () => {
    const user = userEvent.setup();
    await renderPage();
    await screen.findByText('First job');

    await user.click(screen.getAllByLabelText('Completar trabajo')[0]);
    await waitFor(() => expect(api.updateQueueItemStatus).toHaveBeenCalledWith('item-1', 'done'));

    await user.click(screen.getAllByLabelText('Cancelar trabajo')[0]);
    await waitFor(() => expect(api.updateQueueItemStatus).toHaveBeenCalledWith('item-1', 'cancelled'));

    await user.click(screen.getAllByLabelText('Mover a otra impresora')[0]);
    await user.click(screen.getByLabelText('Impresora destino'));
    await user.click(screen.getByRole('option', { name: 'Beta' }));

    await waitFor(() => expect(api.moveQueueItem).toHaveBeenCalledWith('item-1', 'printer-2'));
  });

  it('R12 animates a card out before removing it on completion', async () => {
    const user = userEvent.setup();
    await renderPage();
    await screen.findByText('First job');

    await user.click(screen.getAllByLabelText('Completar trabajo')[0]);

    const exiting = screen.getByText('First job').closest('article');
    expect(exiting?.className).toContain('opacity-0');
    expect(exiting?.className).toContain('translate-x-3');

    await waitFor(() => {
      expect(screen.getByText('First job').closest('article')?.className).not.toContain('opacity-0');
    });
  });

  it('R12 refetches the queue board after complete and move mutations without remounting', async () => {
    const user = userEvent.setup();
    await renderPage();
    await screen.findByText('First job');

    const initialFetches = vi.mocked(api.fetchPrinterQueue).mock.calls.length;
    expect(initialFetches).toBe(1);

    await user.click(screen.getAllByLabelText('Completar trabajo')[0]);
    await waitFor(() => expect(api.fetchPrinterQueue).toHaveBeenCalledTimes(initialFetches + 1));
    expect(screen.getByText('First job')).toBeTruthy();

    await user.click(screen.getAllByLabelText('Mover a otra impresora')[0]);
    await user.click(screen.getByLabelText('Impresora destino'));
    await user.click(screen.getByRole('option', { name: 'Beta' }));
    await waitFor(() => expect(api.fetchPrinterQueue).toHaveBeenCalledTimes(initialFetches + 2));
    expect(screen.getByText('First job')).toBeTruthy();
  });

  it('R12 refetches the queue board after creating a manual item', async () => {
    const user = userEvent.setup();
    await renderPage();
    await screen.findByText('First job');

    const initialFetches = vi.mocked(api.fetchPrinterQueue).mock.calls.length;

    await user.click(screen.getByRole('button', { name: 'Trabajo manual' }));
    await user.type(screen.getByLabelText('Título'), 'Calibrar cama');
    await user.click(screen.getByRole('button', { name: 'Agregar' }));

    await waitFor(() => expect(api.fetchPrinterQueue).toHaveBeenCalledTimes(initialFetches + 1));
    expect(screen.getByText('First job')).toBeTruthy();
  });

  it.each([
    ['Completar trabajo', 'done'],
    ['Cancelar trabajo', 'cancelled'],
  ])('R7 prunes local queue-order memory after %s', async (label, status) => {
    const user = userEvent.setup();
    window.localStorage.setItem('flayer-printer-queue-order:v1', JSON.stringify({
      'printer-1': ['item-1', 'item-2'],
      'printer-2': ['item-3', 'item-1'],
    }));

    await renderPage();
    await screen.findByText('First job');

    await user.click(screen.getAllByLabelText(label)[0]);

    await waitFor(() => expect(api.updateQueueItemStatus).toHaveBeenCalledWith('item-1', status));
    const memory = JSON.parse(window.localStorage.getItem('flayer-printer-queue-order:v1') ?? '{}');
    expect(memory['printer-1']).toEqual(['item-2']);
    expect(memory['printer-2']).toEqual(['item-3']);
  });

  it('R6 prunes local queue-order memory after moving an item', async () => {
    const user = userEvent.setup();
    window.localStorage.setItem('flayer-printer-queue-order:v1', JSON.stringify({
      'printer-1': ['item-1', 'item-2'],
      'printer-2': ['item-3', 'item-1'],
    }));

    await renderPage();
    await screen.findByText('First job');

    await user.click(screen.getAllByLabelText('Mover a otra impresora')[0]);
    await user.click(screen.getByLabelText('Impresora destino'));
    await user.click(screen.getByRole('option', { name: 'Beta' }));

    await waitFor(() => expect(api.moveQueueItem).toHaveBeenCalledWith('item-1', 'printer-2'));
    const memory = JSON.parse(window.localStorage.getItem('flayer-printer-queue-order:v1') ?? '{}');
    expect(memory['printer-1']).toEqual(['item-2']);
    expect(memory['printer-2']).toEqual(['item-3']);
  });

  it('R12 API errors render inline and keep the board visible', async () => {
    const user = userEvent.setup();
    vi.mocked(api.updateQueueItemStatus).mockRejectedValue(new Error('Falló cola'));
    await renderPage();
    await screen.findByText('First job');

    await user.click(screen.getAllByLabelText('Completar trabajo')[0]);

    expect(await screen.findByText('Falló cola')).toBeTruthy();
    expect(screen.getByText('First job')).toBeTruthy();
  });
});
