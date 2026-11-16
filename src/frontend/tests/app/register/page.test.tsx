import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';

// A grid track declared with a min other than 0 (`1fr`, `1.1fr`) keeps
// min-width:auto, so a wide child inside it can push the layout past the viewport.
// Only `minmax(0, …)` is safe. A regex cannot express this reliably, because the
// leading digits of `0.85fr` may be consumed by the match and shift the prefix.
function hasAutoMinTrack(className: string): boolean {
  for (const match of className.matchAll(/[\d.]*fr/g)) {
    if (className.slice(Math.max(0, match.index - 9), match.index) !== 'minmax(0,') return true;
  }
  return false;
}
import userEvent from '@testing-library/user-event';

const push = vi.fn();
const register = vi.fn();

vi.mock('next/navigation', () => ({
  useRouter: () => ({ push }),
}));

vi.mock('@/app/auth-context', () => ({
  useAuth: () => ({
    user: null,
    loading: false,
    login: vi.fn(),
    register,
    verifyOtp: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  }),
}));

async function renderRegister() {
  const { default: RegisterPage } = await import('@/app/register/page');
  return render(<RegisterPage />);
}

describe('RegisterPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    register.mockResolvedValue(undefined);
  });

  it('R1 renders business name, profile color, currency and language defaults/options plus login link', async () => {
    await renderRegister();

    expect(screen.getByRole('textbox', { name: /^Nombre$/ })).toBeTruthy();
    expect(screen.getByRole('textbox', { name: /Nombre del Negocio/ })).toBeTruthy();
    expect(screen.getByRole('textbox', { name: /Email/ })).toBeTruthy();
    expect(screen.getByLabelText(/Contraseña/)).toBeTruthy();
    expect((screen.getByLabelText('Color de tu panel en hexadecimal') as HTMLInputElement).value).toBe('#E66B2E');
    expect(document.querySelector('.rcp-saturation')).not.toBeNull();
    expect(document.querySelector('.rcp-hue')).not.toBeNull();
    expect(document.querySelector('button[aria-pressed]')).toBeNull();
    expect((screen.getByRole('combobox', { name: /Moneda/ }) as HTMLSelectElement).value).toBe('ARS');
    expect((screen.getByRole('combobox', { name: /Idioma/ }) as HTMLSelectElement).value).toBe('Español');
    for (const currency of ['ARS', 'USD', 'EUR', 'BRL', 'GBP', 'MXN']) {
      expect(screen.getByRole('option', { name: new RegExp(currency) })).toBeTruthy();
    }
    expect(screen.getByRole('option', { name: 'Español' })).toBeTruthy();
    expect(screen.getByRole('option', { name: 'English' })).toBeTruthy();
    expect(screen.getByRole('link', { name: /iniciar sesión/i })).toHaveProperty('href', expect.stringContaining('/login'));
  });

  it('R3 submits valid registration payload without language and continues into inline OTP verification', async () => {
    const user = userEvent.setup();
    await renderRegister();

    await user.type(screen.getByRole('textbox', { name: /^Nombre$/ }), 'Maker One');
    await user.type(screen.getByRole('textbox', { name: /Nombre del Negocio/ }), 'Maker Studio');
    await user.type(screen.getByRole('textbox', { name: /Email/ }), 'maker@example.com');
    await user.type(screen.getByLabelText(/Contraseña/), 'securepass123');
    const colorField = screen.getByLabelText('Color de tu panel en hexadecimal');
    await user.clear(colorField);
    await user.type(colorField, '#db2777');
    await user.selectOptions(screen.getByRole('combobox', { name: /Moneda/ }), 'MXN');
    await user.selectOptions(screen.getByRole('combobox', { name: /Idioma/ }), 'English');
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }));

    await waitFor(() => expect(register).toHaveBeenCalledWith({
      name: 'Maker One',
      business_name: 'Maker Studio',
      email: 'maker@example.com',
      password: 'securepass123',
      currency: 'MXN',
      primary_color: '#DB2777',
    }));
    expect(register.mock.calls[0][0]).not.toHaveProperty('language');
    expect(push).not.toHaveBeenCalled();
    expect(screen.getByTestId('otp-card')).toBeTruthy();
    expect(screen.getByText('02 · Código por email')).toBeTruthy();
    expect(screen.getByText(/maker@example.com/)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Cuenta creada' })).toHaveProperty('disabled', true);
    expect(screen.getByRole('textbox', { name: /^Nombre$/ })).toHaveProperty('disabled', true);
  });

  it('R4 shows duplicate-email errors without clearing valid fields', async () => {
    const user = userEvent.setup();
    register.mockRejectedValue(new Error('Este email ya está siendo usado.'));
    await renderRegister();

    await user.type(screen.getByRole('textbox', { name: /^Nombre$/ }), 'Maker One');
    await user.type(screen.getByRole('textbox', { name: /Nombre del Negocio/ }), 'Maker Studio');
    await user.type(screen.getByRole('textbox', { name: /Email/ }), 'maker@example.com');
    await user.type(screen.getByLabelText(/Contraseña/), 'securepass123');
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }));

    expect(await screen.findByText('Este email ya está siendo usado.')).toBeTruthy();
    expect((screen.getByRole('textbox', { name: /^Nombre$/ }) as HTMLInputElement).value).toBe('Maker One');
    expect((screen.getByRole('textbox', { name: /Nombre del Negocio/ }) as HTMLInputElement).value).toBe('Maker Studio');
    expect((screen.getByRole('textbox', { name: /Email/ }) as HTMLInputElement).value).toBe('maker@example.com');
  });

  it('R7 blocks invalid client data before sending registration', async () => {
    const user = userEvent.setup();
    await renderRegister();

    await user.type(screen.getByRole('textbox', { name: /^Nombre$/ }), '   ');
    await user.type(screen.getByRole('textbox', { name: /Email/ }), 'not-an-email');
    await user.type(screen.getByLabelText(/Contraseña/), 'short');
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }));

    expect(await screen.findByText('Ingresá un nombre, email válido, contraseña de al menos 8 caracteres y moneda.')).toBeTruthy();
    expect(register).not.toHaveBeenCalled();
  });

  it('R14 re-tints the page atmosphere from the chosen brand color', async () => {
    const user = userEvent.setup();
    const { container } = await renderRegister();
    const page = container.firstElementChild as HTMLElement;

    expect(page.getAttribute('style')).toContain('--brand: #E66B2E');
    expect(document.querySelector('.aurora-blob')).not.toBeNull();

    const colorField = screen.getByLabelText('Color de tu panel en hexadecimal');
    await user.clear(colorField);
    await user.type(colorField, '#0fa3a3');
    const style = page.getAttribute('style') ?? '';
    expect(style).toContain('--brand: #0FA3A3');
    expect(style).toContain('--brand-1:');
    expect(style).toContain('--brand-2:');
  });

  it('R16 fits the viewport width with no horizontal scrolling', async () => {
    const { container } = await renderRegister();
    const page = container.firstElementChild as HTMLElement;

    expect(page.className).toContain('w-full');
    expect(page.className).toContain('overflow-x-clip');

    const layout = screen.getByTestId('register-layout');
    expect(layout.className).toContain('w-full');
    expect(hasAutoMinTrack(layout.className)).toBe(false);
    expect(layout.className).toContain('minmax(0,');
    // One column by default, so the two halves stack instead of squeezing.
    expect(layout.className).toContain('grid-cols-1');
  });

  it('R17 splits the form into an identity card and a preferences card with one shared action row', async () => {
    const { container } = await renderRegister();

    const cards = Array.from(container.querySelectorAll('form > div > section.card'));
    expect(cards).toHaveLength(2);

    const [identity, preferences] = cards;
    expect(identity.textContent).toContain('Crear cuenta');
    expect(identity.querySelector('input[type="password"]')).not.toBeNull();
    expect(identity.textContent).not.toContain('Moneda');

    expect(preferences.textContent).toContain('Marca y preferencias');
    expect(preferences.querySelector('#register-currency')).not.toBeNull();
    expect(preferences.querySelector('#register-language')).not.toBeNull();
    expect(preferences.querySelector('input[type="password"]')).toBeNull();

    // The submit and sign-in actions live outside both cards, in one row that is
    // as wide as the two cards together.
    const actions = container.querySelector('form > div:last-of-type') as HTMLElement;
    expect(cards.some((card) => card.contains(actions))).toBe(false);
    expect(screen.getByRole('button', { name: 'Crear cuenta' })).toBeTruthy();
    expect(screen.getByRole('link', { name: /iniciar sesión/i })).toHaveProperty(
      'href',
      expect.stringContaining('/login'),
    );
  });

  it('R18 groups the form in a token-based tray and keeps the two cards collapsible', async () => {    const { container } = await renderRegister();
    const tray = container.querySelector('main > div.card') as HTMLElement;
    const form = container.querySelector('form') as HTMLFormElement;

    // On-system surface: the tray may only use declared tokens, never a raw
    // palette step such as bg-slate-700.
    expect(tray.className).toContain('bg-canvas/70');
    expect(tray.className).toContain('border-line');
    expect(tray.className).not.toMatch(/bg-slate-\d|bg-gray-\d/);
    // The animated brand hairline was rejected as ugly; it must not creep back.
    expect(tray.className).not.toContain('card-accent-edge');
    expect(container.innerHTML).not.toContain('flow-rule');

    const cardGrid = form.querySelector(':scope > div') as HTMLElement;
    expect(cardGrid.className).toContain('grid-cols-1');
    expect(cardGrid.className).toContain('md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]');
    expect(hasAutoMinTrack(cardGrid.className)).toBe(false);
  });

  it('R20 shows the logo and the picked-color atmosphere', async () => {
    const { container } = await renderRegister();

    expect(screen.getByAltText('Flayer')).toHaveProperty('src', expect.stringContaining('/iso_'));
    expect(container.querySelector('.aurora-calm')).not.toBeNull();
    expect((container.firstElementChild as HTMLElement).getAttribute('style')).toContain('--brand: #E66B2E');
  });

  it('R19 colors brand text from the live pick instead of the app theme', async () => {
    const { container } = await renderRegister();

    // The app theme's primary is a fixed orange, so brand-colored type must not
    // come from `text-primary` if it is meant to follow the pick.
    expect(container.innerHTML).not.toContain('text-primary');
    const brandInk = container.querySelectorAll('.brand-ink');
    // left eyebrow + three numerals + one eyebrow per card
    expect(brandInk).toHaveLength(6);

    const style = (container.firstElementChild as HTMLElement).getAttribute('style') ?? '';
    expect(style).toContain('--brand: #E66B2E');
    expect(style).toMatch(/--brand-ink-dark: #[0-9A-F]{6}/i);
    expect(style).toMatch(/--brand-ink-light: #[0-9A-F]{6}/i);
  });
});
