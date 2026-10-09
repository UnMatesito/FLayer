import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@mui/material/styles';
import { buildTheme } from '@/app/theme';
import { DashboardFeedbackProvider } from '../../feedback';
import type { Filament } from '@/app/api';
import * as api from '@/app/api';

const push = vi.fn();

vi.mock('next/navigation', () => ({
  useRouter: () => ({ push }),
}));

vi.mock('@/app/api', async (importOriginal) => {
  const actual = await importOriginal<typeof api>();
  return {
    ...actual,
    fetchFilaments: vi.fn(),
    createFilament: vi.fn(),
    updateFilament: vi.fn(),
  };
});

async function renderFilamentsPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const { default: FilamentsPage } = await import('./page');
  return render(
    <QueryClientProvider client={client}>
      <ThemeProvider theme={buildTheme(null)}>
        <DashboardFeedbackProvider>
          <FilamentsPage />
        </DashboardFeedbackProvider>
      </ThemeProvider>
    </QueryClientProvider>,
  );
}

describe('FilamentsPage add drawer color selection', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.fetchFilaments).mockResolvedValue([] as Filament[]);
  });

  it('R1 offers a tonal square instead of a bare color input and sends the picked hex', async () => {
    const user = userEvent.setup();
    vi.mocked(api.createFilament).mockResolvedValue({} as Filament);
    await renderFilamentsPage();

    await user.click(await screen.findByRole('button', { name: 'Agregar Filamento' }));

    expect(document.querySelector('input[type="color"]')).toBeNull();
    expect(document.querySelector('button[aria-pressed]')).toBeNull();

    await user.type(screen.getByRole('textbox', { name: 'Nombre de color' }), 'Violeta');
    const colorField = screen.getByLabelText('Color del filamento en hexadecimal');
    await user.clear(colorField);
    await user.type(colorField, '#8b5cf6');
    await user.click(screen.getByRole('button', { name: 'Guardar' }));

    await waitFor(() =>
      expect(api.createFilament).toHaveBeenCalledWith(
        expect.objectContaining({ color_name: 'Violeta', color_hex: '#8B5CF6' }),
      ),
    );
  });

  it('R1 keeps the drawer compact and reveals the spectrum only on request', async () => {
    const user = userEvent.setup();
    await renderFilamentsPage();

    await user.click(await screen.findByRole('button', { name: 'Agregar Filamento' }));

    expect(document.querySelector('.rcp-saturation')).toBeNull();
    expect(document.querySelector('.rcp-hue')).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Ajustar el tono exacto' }));
    expect(document.querySelector('.rcp-saturation')).not.toBeNull();
    expect(document.querySelector('.rcp-hue')).not.toBeNull();
  });
});
