import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import * as api from '@/app/api';
import { applyFavicon, AuthProvider, useAuth } from '@/app/auth-context';

vi.mock('next/navigation', () => ({
  usePathname: () => currentPath,
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock('@/app/api', () => ({
  fetchMe: vi.fn().mockResolvedValue({
    id: 'u1',
    email: 'maker@example.com',
    name: 'Maker',
    business_name: 'Maker Studio',
    primary_color: null,
    logo_url: null,
    favicon_url: '/uploads/favicon-user.png?v=1',
    currency: 'ARS',
  }),
  login: vi.fn(),
  registerUser: vi.fn(),
  logout: vi.fn(),
  verifyOtp: vi.fn(),
}));

let currentPath = '/dashboard';

describe('applyFavicon', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    document.head.innerHTML = '';
  });

  it('uses the backend favicon URL as-is and resets to the default logo', () => {
    applyFavicon('/uploads/favicon-user.png?v=123');
    expect(document.querySelector<HTMLLinkElement>('link[rel="icon"]')?.getAttribute('href')).toBe('/uploads/favicon-user.png?v=123');
    expect(document.querySelector<HTMLLinkElement>('link[rel="icon"]')?.getAttribute('href')).not.toContain('Date.now');

    applyFavicon(null);
    expect(document.querySelector<HTMLLinkElement>('link[rel="icon"]')?.getAttribute('href')).toBe('/logo.svg');
  });

  it('collapses duplicate icon links into a single favicon link', () => {
    document.head.innerHTML =
      '<link rel="icon" href="/logo.svg" /><link rel="shortcut icon" href="/stale.png" />';

    applyFavicon('/uploads/favicon-user.png?v=9');

    const icons = document.querySelectorAll<HTMLLinkElement>('link[rel~="icon"]');
    expect(icons).toHaveLength(1);
    expect(icons[0].getAttribute('href')).toBe('/uploads/favicon-user.png?v=9');
  });

  it('re-asserts the favicon when a foreign metadata icon link appears', async () => {
    currentPath = '/dashboard';
    render(
      <AuthProvider>
        <p>child</p>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(document.querySelector<HTMLLinkElement>('link[rel="icon"]')?.getAttribute('href')).toBe('/uploads/favicon-user.png?v=1');
    });

    document.head.insertAdjacentHTML('beforeend', '<link rel="icon" href="/logo.svg" />');

    await waitFor(() => {
      const icons = document.querySelectorAll<HTMLLinkElement>('link[rel~="icon"]');
      expect(icons).toHaveLength(1);
      expect(icons[0].getAttribute('href')).toBe('/uploads/favicon-user.png?v=1');
    });
  });

  it('re-applies the favicon after a client-side navigation wipes the head', async () => {
    currentPath = '/dashboard';
    const { rerender } = render(
      <AuthProvider>
        <p>child</p>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(document.querySelector<HTMLLinkElement>('link[rel="icon"]')?.getAttribute('href')).toBe('/uploads/favicon-user.png?v=1');
    });

    currentPath = '/orders';
    document.head.innerHTML = '<link rel="icon" href="/logo.svg" />';

    rerender(
      <AuthProvider>
        <p>child</p>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(document.querySelector<HTMLLinkElement>('link[rel="icon"]')?.getAttribute('href')).toBe('/uploads/favicon-user.png?v=1');
    });
  });
});

function RegisterProbe() {
  const { user, register } = useAuth();
  return (
    <div>
      <p>{user?.email ?? 'sin usuario'}</p>
      <button
        type="button"
        onClick={() => register({ name: 'New User', email: 'new@example.com', password: 'securepass123', currency: 'MXN' })}
      >
        Registrar
      </button>
    </div>
  );
}

describe('AuthProvider registration', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    document.head.innerHTML = '';
  });

  it('stores the OTP-pending user returned by registration', async () => {
    const user = userEvent.setup();
    vi.mocked(api.fetchMe).mockRejectedValueOnce(new Error('not authenticated'));
    vi.mocked(api.registerUser).mockResolvedValue({
      otp_required: true,
      user: {
        id: 'u2',
        email: 'new@example.com',
        name: 'New User',
        business_name: null,
        primary_color: null,
        logo_url: null,
        favicon_url: null,
        currency: 'MXN',
      },
    });

    render(
      <AuthProvider>
        <RegisterProbe />
      </AuthProvider>
    );

    await user.click(screen.getByRole('button', { name: 'Registrar' }));

    await waitFor(() => expect(screen.getByText('new@example.com')).toBeTruthy());
  });
});
