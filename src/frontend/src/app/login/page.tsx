'use client';

import Link from 'next/link';
import { useState } from 'react';
import { Alert, Button, TextField, useTheme } from '@mui/material';
import { useAuth } from '../auth-context';
import AuroraBackground from '@/components/AuroraBackground';
import { brandAtmosphere } from '@/components/brand-colors';
import { deriveAccent } from '../theme';
import { FlayerLogo } from '@/components/FlayerLogo';
import type { CSSProperties } from 'react';
import OtpCard from '../otp-card';

const PROMISES = [
  { index: '01', label: 'Presupuestos' },
  { index: '02', label: 'Materiales y stock' },
  { index: '03', label: 'Una cola por impresora' },
] as const;

export default function LoginPage() {
  const { login } = useAuth();
  const theme = useTheme();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [otpVisible, setOtpVisible] = useState(false);

  // No picker on this page, so the mark and the aurora follow the app's own brand
  // color — the same system the register page applies to the color that was picked.
  const brandColor = theme.palette.primary.main;
  const accent = deriveAccent(brandColor);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(email, password);
      setOtpVisible(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="relative isolate flex min-h-dvh w-full flex-col overflow-x-clip lg:h-dvh lg:overflow-hidden"
      style={brandAtmosphere(brandColor) as CSSProperties}
    >
      <AuroraBackground color={brandColor} />

      <header className="flex w-full shrink-0 items-center justify-between gap-4 px-5 py-5 sm:px-8 lg:px-12 lg:py-4">
        <Link href="/" aria-label="Flayer — inicio" className="block shrink-0">
          <FlayerLogo size={24} />
        </Link>
        <Link
          href="/register"
          className="whitespace-nowrap text-sm font-medium text-slate transition-colors hover:text-ink"
        >
          Crear una cuenta
        </Link>
      </header>

      <main
        data-testid="login-layout"
        className="mx-auto grid w-full flex-1 grid-cols-1 items-start gap-8 px-5 pb-10 pt-2 sm:px-8 lg:min-h-0 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:items-center lg:gap-14 lg:px-12 lg:pb-8 lg:pt-0"
      >
        <section className="min-w-0 max-w-xl">
          <p className="brand-ink mb-4 font-mono text-xs font-medium uppercase tracking-widest">
            Impresión 3D · bajo pedido
          </p>
          <h1 className="max-w-lg break-words text-4xl font-bold leading-[1.1] tracking-tight sm:text-5xl">
            Volvé a
            <br />
            tu taller.
          </h1>
          <p className="mt-6 max-w-md text-base leading-relaxed text-slate">
            Presupuestos, materiales y la cola de cada impresora, en el mismo lugar
            donde los dejaste.
          </p>
          <ul className="mt-8 hidden max-w-md flex-col gap-3 lg:flex">
            {PROMISES.map((promise) => (
              <li key={promise.label} className="flex items-baseline gap-4">
                <span className="brand-ink font-mono text-xs font-medium tabular-nums">
                  {promise.index}
                </span>
                <span className="text-sm text-slate">{promise.label}</span>
              </li>
            ))}
          </ul>
        </section>

        <div
          className="card min-w-0 rounded-2xl border border-line bg-canvas/70 p-4 backdrop-blur-sm sm:p-5"
          data-testid="login-auth-tray"
        >
          <div
            className={`grid min-w-0 grid-cols-1 gap-4 transition-[grid-template-columns] duration-500 ease-out ${
              otpVisible ? 'md:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]' : ''
            }`}
          >
            <form
              onSubmit={handleSubmit}
              noValidate
              autoComplete="on"
              className="card min-w-0 rounded-xl border border-line bg-snow p-5"
            >
              <p className="brand-ink mb-1.5 font-mono text-[0.6875rem] font-medium uppercase tracking-widest">
                01 · Acceso
              </p>
              <h2 className="mb-1 text-[1.375rem] font-semibold leading-tight">Iniciar sesión</h2>
              <p className="mb-4 text-xs leading-relaxed text-slate">
                Ingresá con el email con el que creaste tu taller.
              </p>
              <div className="flex flex-col gap-3">
                {error && <Alert severity="error">{error}</Alert>}
                <TextField
                  label="Email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="email"
                  required
                  fullWidth
                  size="small"
                  autoFocus
                  disabled={otpVisible}
                />
                <TextField
                  label="Contraseña"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                  fullWidth
                  size="small"
                  disabled={otpVisible}
                />
              </div>
              <div className="mt-4 flex min-w-0 flex-col gap-2 sm:flex-row sm:items-center sm:gap-3">
                <Button
                  type="submit"
                  variant="contained"
                  size="medium"
                  disabled={loading || otpVisible}
                  className="!rounded-lg"
                  sx={{
                    bgcolor: accent.main,
                    color: accent.contrastText,
                    '&:hover': { bgcolor: accent.dark },
                    flex: { sm: '1 1 auto' },
                  }}
                >
                  {otpVisible ? 'Credenciales listas' : loading ? 'Ingresando...' : 'Ingresar'}
                </Button>
                {!otpVisible && (
                  <p className="text-sm text-slate sm:ml-1">
                    No tienes cuenta?{' '}
                    <Link href="/register" className="brand-ink font-semibold hover:text-ink">
                      Crear una
                    </Link>
                  </p>
                )}
              </div>
            </form>

            {otpVisible && (
              <div className="auth-step-enter min-w-0 transform-gpu">
                <OtpCard
                  email={email.trim()}
                  accentSx={{
                    bgcolor: accent.main,
                    color: accent.contrastText,
                    '&:hover': { bgcolor: accent.dark },
                  }}
                />
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
