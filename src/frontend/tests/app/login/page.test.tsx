import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import LoginPage from '@/app/login/page';

const push = vi.fn();
const login = vi.fn();

vi.mock('next/navigation', () => ({
  useRouter: () => ({ push }),
}));

vi.mock('@/app/auth-context', () => ({
  useAuth: () => ({
    user: null,
    loading: false,
    login,
    register: vi.fn(),
    verifyOtp: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  }),
}));

/** A grid track with a non-zero min keeps min-width:auto, so a wide child could
 *  push the layout past the viewport. Only `minmax(0, …)` is safe. */
function hasAutoMinTrack(className: string): boolean {
  for (const match of className.matchAll(/[\d.]*fr/g)) {
    if (className.slice(Math.max(0, match.index - 9), match.index) !== 'minmax(0,') return true;
  }
  return false;
}

describe('LoginPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    login.mockResolvedValue(undefined);
  });

  it('R13 links visitors without an account to registration', () => {
    render(<LoginPage />);

    expect(screen.getByText('No tienes cuenta?')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Crear una' })).toHaveProperty(
      'href',
      expect.stringContaining('/register'),
    );
  });

  it('R20 wears the same shell as the register page', () => {
    const { container } = render(<LoginPage />);
    const page = container.firstElementChild as HTMLElement;

    // viewport-pinned, never a page-width cap, and no sideways scroll
    expect(page.className).toContain('min-h-dvh');
    expect(page.className).toContain('overflow-x-clip');
    expect(page.className).toContain('lg:h-dvh');
    expect(page.className).toContain('lg:overflow-hidden');
    expect(page.className).not.toContain('max-w-');

    const layout = screen.getByTestId('login-layout');
    expect(layout.className).toContain('w-full');
    expect(layout.className).toContain('grid-cols-1');
    expect(hasAutoMinTrack(layout.className)).toBe(false);

    // the aurora, driven by the app brand color since there is no picker here
    const style = page.getAttribute('style') ?? '';
    expect(style).toContain('--brand:');
    expect(style).toContain('--brand-1:');
    expect(container.querySelector('.aurora-calm')).not.toBeNull();

    // token-based tray, and brand text from the live brand color, not `text-primary`
    const tray = screen.getByTestId('login-auth-tray');
    expect(tray.className).toContain('bg-canvas/70');
    expect(tray.className).toContain('border-line');
    expect(container.querySelector('.brand-ink')).not.toBeNull();
    expect(container.innerHTML).not.toContain('text-primary');
  });

  it('R20 shows the logo and the brand-color atmosphere', () => {
    const { container } = render(<LoginPage />);

    expect(screen.getByAltText('Flayer')).toHaveProperty('src', expect.stringContaining('/iso_'));
    expect(container.querySelector('.aurora-calm')).not.toBeNull();
    expect(container.firstElementChild?.getAttribute('style')).toContain('--brand:');
  });

  it('continues into OTP verification on the same login view after credentials pass', async () => {
    const user = userEvent.setup();
    render(<LoginPage />);

    await user.type(screen.getByRole('textbox', { name: /Email/ }), 'maker@example.com');
    await user.type(screen.getByLabelText(/Contraseña/), 'password123');
    await user.click(screen.getByRole('button', { name: 'Ingresar' }));

    await waitFor(() => expect(login).toHaveBeenCalledWith('maker@example.com', 'password123'));
    expect(push).not.toHaveBeenCalled();
    expect(screen.getByTestId('otp-card')).toBeTruthy();
    expect(screen.getByText('02 · Código por email')).toBeTruthy();
    expect(screen.getByText(/maker@example.com/)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Credenciales listas' })).toHaveProperty('disabled', true);
    expect(screen.getByRole('textbox', { name: /Email/ })).toHaveProperty('disabled', true);
  });
});
