import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import type { Product } from '@/app/api';
import ProductSelector from '@/components/ProductSelector';

it('pages active cards in two rows and keeps a selected quantity across navigation and resizing', async () => {
  let width = 800;
  let resize: (() => void) | undefined;
  const widthSpy = vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width);
  vi.stubGlobal('ResizeObserver', class {
    constructor(callback: () => void) { resize = callback; }
    observe() {}
    disconnect() {}
  });

  try {
    const products: Product[] = Array.from({ length: 11 }, (_, index) => ({
      id: String(index + 1),
      user_id: 'owner',
      name: `Producto ${index + 1}`,
      description: null,
      price: 100,
      stock_quantity: 10,
      image_url: null,
      is_active: index !== 1,
      created_at: '',
      updated_at: '',
    }));
    const user = userEvent.setup();
    render(<ProductSelector
      products={products}
      lineItems={[{ product_id: '1', name: 'Producto 1', quantity: 3, unit_price: 100 }]}
      selectedIds={new Set(['1'])}
      onAdd={vi.fn()}
      onUpdateQuantity={vi.fn()}
      onRemove={vi.fn()}
    />);

    const previous = screen.getByRole<HTMLButtonElement>('button', { name: 'Página anterior de productos' });
    const next = screen.getByRole<HTMLButtonElement>('button', { name: 'Página siguiente de productos' });
    expect(screen.getAllByRole('heading')).toHaveLength(8);
    expect(screen.queryByRole('heading', { name: 'Producto 2' })).toBeNull();
    expect(screen.getByText('Página 1 de 2')).toBeTruthy();
    expect(previous.disabled).toBe(true);

    await user.click(next);
    expect(screen.getAllByRole('heading')).toHaveLength(2);
    expect(screen.getByRole('heading', { name: 'Producto 10' })).toBeTruthy();
    expect(next.disabled).toBe(true);

    act(() => {
      width = 390;
      resize?.();
    });
    expect(screen.getByText('Página 5 de 5')).toBeTruthy();
    expect(screen.getAllByRole('heading')).toHaveLength(2);
    expect(screen.getByRole('heading', { name: 'Producto 10' })).toBeTruthy();

    for (let click = 0; click < 4; click += 1) await user.click(previous);
    expect(screen.getByText('Página 1 de 5')).toBeTruthy();
    expect(screen.getByRole<HTMLInputElement>('spinbutton').value).toBe('3');
  } finally {
    widthSpy.mockRestore();
    vi.unstubAllGlobals();
  }
});
