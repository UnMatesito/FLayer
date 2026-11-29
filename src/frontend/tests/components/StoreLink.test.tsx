import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@mui/material/styles';
import StoreLink from '@/components/StoreLink';
import { buildTheme } from '@/app/theme';
import * as api from '@/app/api';

vi.mock('@/app/api', async (importOriginal) => {
  const actual = await importOriginal<typeof api>();
  return {
    ...actual,
    fetchStoreToken: vi.fn(),
    createStoreToken: vi.fn(),
    regenerateStoreToken: vi.fn(),
  };
});

const url = (token: string) => `http://localhost:3000/order-form?token=${token}`;

function renderLink() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider theme={buildTheme(null)}>
        <StoreLink />
      </ThemeProvider>
    </QueryClientProvider>,
  );
}

function setupUser() {
  const user = userEvent.setup();
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: { writeText },
  });
  return { user, writeText };
}

describe('StoreLink fresh client links (R42–R50)', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(api.fetchStoreToken).mockResolvedValue({ token: 'initial', url: url('initial') });
    vi.mocked(api.regenerateStoreToken).mockResolvedValue({ token: 'rotated', url: url('rotated') });
  });

  it('R59 explains when form links expire', async () => {
    renderLink();
    expect(await screen.findByText(/Cada enlace vence 2 horas después de crearse\./)).toBeTruthy();
    expect(await screen.findByRole('button', { name: 'Copiar link' })).toBeTruthy();
  });

  it('R42 creates a different link for each copy control and copies the returned URL', async () => {
    const { user, writeText } = setupUser();
    vi.mocked(api.createStoreToken)
      .mockResolvedValueOnce({ token: 'client1', url: url('client1') })
      .mockResolvedValueOnce({ token: 'client2', url: url('client2') });
    renderLink();
    await user.click(await screen.findByRole('button', { name: 'Copiar link' }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(url('client1')));
    expect(screen.getByDisplayValue(url('client1'))).toBeTruthy();
    await user.click(screen.getByRole('button', { name: 'Copiar enlace del formulario' }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(url('client2')));
    expect(screen.getByDisplayValue(url('client2'))).toBeTruthy();
    expect(api.createStoreToken).toHaveBeenCalledTimes(2);
  });

  it('R44 keeps a created link visible and reports clipboard failure', async () => {
    const { user, writeText } = setupUser();
    vi.mocked(api.createStoreToken).mockResolvedValue({ token: 'client1', url: url('client1') });
    writeText.mockRejectedValue(new Error('denied'));
    renderLink();
    await user.click(await screen.findByRole('button', { name: 'Copiar link' }));
    const input = await screen.findByDisplayValue<HTMLInputElement>(url('client1'));
    expect(input.selectionStart).toBe(0);
    expect(input.selectionEnd).toBe(url('client1').length);
    expect(await screen.findByText(/No se pudo copiar/)).toBeTruthy();
    expect(screen.queryByText('Link copiado al portapapeles')).toBeNull();
  });

  it('R45 preserves the displayed URL if link creation fails', async () => {
    const { user, writeText } = setupUser();
    vi.mocked(api.createStoreToken).mockRejectedValue(new Error('offline'));
    renderLink();
    await user.click(await screen.findByRole('button', { name: 'Copiar link' }));
    expect(await screen.findByText(/No se pudo crear/)).toBeTruthy();
    expect(screen.getByDisplayValue(url('initial'))).toBeTruthy();
    expect(writeText).not.toHaveBeenCalled();
  });

  it('R42 prevents a second copy while link creation is pending', async () => {
    const { user } = setupUser();
    let finish: (value: { token: string; url: string }) => void = () => {};
    vi.mocked(api.createStoreToken).mockReturnValue(new Promise(resolve => { finish = resolve; }));
    renderLink();
    await user.click(await screen.findByRole('button', { name: 'Copiar link' }));
    expect((screen.getByRole('button', { name: 'Copiar enlace del formulario' }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole('button', { name: 'Creando enlace...' }) as HTMLButtonElement).disabled).toBe(true);
    finish({ token: 'client1', url: url('client1') });
    await waitFor(() => expect(screen.getByDisplayValue(url('client1'))).toBeTruthy());
    expect(api.createStoreToken).toHaveBeenCalledTimes(1);
  });

  it('R50 asks before revoking old links', async () => {
    const { user } = setupUser();
    renderLink();
    await user.click(await screen.findByRole('button', { name: 'Revocar enlaces anteriores' }));
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByText(/dejarán de funcionar/)).toBeTruthy();
    expect(api.regenerateStoreToken).not.toHaveBeenCalled();
    await user.click(within(dialog).getByRole('button', { name: 'Cancelar' }));
    expect(api.regenerateStoreToken).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    await user.click(screen.getByRole('button', { name: 'Revocar enlaces anteriores' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Revocar y crear enlace' }));
    await waitFor(() => expect(api.regenerateStoreToken).toHaveBeenCalledTimes(1));
    expect(await screen.findByDisplayValue(url('rotated'))).toBeTruthy();
  });

  it('R50 preserves the old link if rotation fails', async () => {
    const { user } = setupUser();
    vi.mocked(api.regenerateStoreToken).mockRejectedValue(new Error('offline'));
    renderLink();
    await user.click(await screen.findByRole('button', { name: 'Revocar enlaces anteriores' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Revocar y crear enlace' }));
    expect(await screen.findByText(/No se pudieron revocar/)).toBeTruthy();
    expect(screen.getByDisplayValue(url('initial'))).toBeTruthy();
  });
});
