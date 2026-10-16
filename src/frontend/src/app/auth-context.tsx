'use client';

import { usePathname, useRouter } from 'next/navigation';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import {
  fetchMe,
  login as apiLogin,
  logout as apiLogout,
  registerUser,
  verifyOtp as apiVerifyOtp,
  type RegisterPayload,
  type User,
} from './api';

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  verifyOtp: (code: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<User>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const DEFAULT_FAVICON_HREF = '/logo.svg';

const ICON_LINK_SELECTOR = 'link[rel~="icon"]';

export function applyFavicon(url: string | null | undefined): void {
  const href = url || DEFAULT_FAVICON_HREF;
  const links = Array.from(document.querySelectorAll<HTMLLinkElement>(ICON_LINK_SELECTOR));
  const target = links[0] ?? document.createElement('link');
  for (const extra of links.slice(1)) {
    extra.remove();
  }
  if (!target.isConnected) {
    target.rel = 'icon';
    document.head.appendChild(target);
  }
  if (target.getAttribute('href') !== href) {
    target.setAttribute('href', href);
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    fetchMe()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    document.title = user?.business_name ? `${user.business_name} - Flayer` : 'Flayer';
  }, [user?.business_name, pathname]);

  useEffect(() => {
    applyFavicon(user?.favicon_url);
  }, [user?.favicon_url, pathname]);

  // Next.js re-injects its metadata icon (`/logo.svg`) into <head> on client
  // navigations; keep re-asserting the tenant favicon so the tab never reverts.
  useEffect(() => {
    if (typeof MutationObserver === 'undefined') return;
    const faviconUrl = user?.favicon_url ?? null;
    const desiredHref = faviconUrl || DEFAULT_FAVICON_HREF;
    const observer = new MutationObserver(() => {
      const icons = document.querySelectorAll<HTMLLinkElement>(ICON_LINK_SELECTOR);
      if (icons.length === 1 && icons[0].getAttribute('href') === desiredHref) return;
      applyFavicon(faviconUrl);
    });
    observer.observe(document.head, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['href', 'rel'],
    });
    return () => observer.disconnect();
  }, [user?.favicon_url]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await apiLogin(email, password);
    setUser(res.user);
  }, []);

  const register = useCallback(async (payload: RegisterPayload) => {
    const res = await registerUser(payload);
    setUser(res.user);
  }, []);

  const verifyOtp = useCallback(async (code: string) => {
    await apiVerifyOtp(code);
    const userData = await fetchMe();
    setUser(userData);
  }, []);

  const logout = useCallback(async () => {
    await apiLogout();
    setUser(null);
    router.push('/login');
  }, [router]);

  const refreshUser = useCallback(async () => {
    const userData = await fetchMe();
    setUser(userData);
    return userData;
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, verifyOtp, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
