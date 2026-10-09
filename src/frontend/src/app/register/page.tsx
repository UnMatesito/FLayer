'use client';

import Link from 'next/link';
import { useState } from 'react';
import { Alert, Button, FormControl, InputLabel, Select, TextField } from '@mui/material';
import { CURRENCY_OPTIONS, type Currency } from '../api';
import { useAuth } from '../auth-context';
import AuroraBackground from '@/components/AuroraBackground';
import BrandColorPicker from '@/components/BrandColorPicker';
import { brandAtmosphere } from '@/components/brand-colors';
import { deriveAccent } from '../theme';
import { FlayerLogo } from '@/components/FlayerLogo';
import type { CSSProperties } from 'react';
import OtpCard from '../otp-card';

const LANGUAGE_OPTIONS = ['Español', 'English'] as const;
const DEFAULT_PROFILE_COLOR = '#E66B2E';

const PROMISES = [
  { index: '01', label: 'Presupuestos' },
  { index: '02', label: 'Materiales y stock' },
  { index: '03', label: 'Una cola por impresora' },
] as const;

function isValidEmail(email: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

export default function RegisterPage() {
  const { register } = useAuth();
  const [name, setName] = useState('');
  const [businessName, setBusinessName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [primaryColor, setPrimaryColor] = useState(DEFAULT_PROFILE_COLOR);
  const [currency, setCurrency] = useState<Currency>('ARS');
  const [language, setLanguage] = useState<(typeof LANGUAGE_OPTIONS)[number]>('Español');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [otpVisible, setOtpVisible] = useState(false);

  const accent = deriveAccent(primaryColor);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    const trimmedName = name.trim();
    const trimmedBusinessName = businessName.trim();
    const trimmedEmail = email.trim();
    const validCurrency = CURRENCY_OPTIONS.some((option) => option.value === currency);
    if (!trimmedName || !isValidEmail(trimmedEmail) || password.length < 8 || !validCurrency) {
      setError('Ingresá un nombre, email válido, contraseña de al menos 8 caracteres y moneda.');
      return;
    }

    setLoading(true);
    try {
      await register({
        name: trimmedName,
        business_name: trimmedBusinessName || null,
        email: trimmedEmail,
        password,
        currency,
        primary_color: primaryColor,
      });
      setOtpVisible(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo crear la cuenta');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="relative isolate flex min-h-dvh w-full flex-col overflow-x-clip lg:h-dvh lg:overflow-hidden"
      style={brandAtmosphere(primaryColor) as CSSProperties}
    >
      <AuroraBackground color={primaryColor} />

      <header className="flex w-full shrink-0 items-center justify-between gap-4 px-5 py-5 sm:px-8 lg:px-12 lg:py-4">
        <Link href="/" aria-label="Flayer — inicio" className="block shrink-0">
          <FlayerLogo size={24} />
        </Link>
        <Link
          href="/login"
          className="whitespace-nowrap text-sm font-medium text-slate transition-colors hover:text-ink"
        >
          Acceso del taller
        </Link>
      </header>

      <main
        data-testid="register-layout"
        className="mx-auto grid w-full flex-1 grid-cols-1 items-start gap-8 px-5 pb-10 pt-2 sm:px-8 lg:min-h-0 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:items-center lg:gap-14 lg:px-12 lg:pb-8 lg:pt-0"
      >
        <section className="min-w-0 max-w-xl">
          <p className="brand-ink mb-4 font-mono text-xs font-medium uppercase tracking-widest">
            Impresión 3D · bajo pedido
          </p>
          <h1 className="max-w-lg break-words text-4xl font-bold leading-[1.1] tracking-tight sm:text-5xl">
            Tu taller,
            <br />
            tu marca.
          </h1>
          <p className="mt-6 max-w-md text-base leading-relaxed text-slate">
            Elegís el acento de tu panel y el resto se arma alrededor: presupuestos,
            materiales y la cola de cada impresora en un solo lugar.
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

        <div className="card min-w-0 rounded-2xl border border-line bg-canvas/70 p-4 backdrop-blur-sm sm:p-5">
          <form onSubmit={handleSubmit} noValidate autoComplete="on">
            <div className="grid min-w-0 grid-cols-1 gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <section className="card min-w-0 rounded-xl border border-line bg-snow p-5">
              <p className="brand-ink mb-1.5 font-mono text-[0.6875rem] font-medium uppercase tracking-widest">
                01 · Identidad
              </p>
              <h2 className="mb-1 text-[1.375rem] font-semibold leading-tight">Crear cuenta</h2>
              <p className="mb-4 text-xs leading-relaxed text-slate">
                Ingresá los datos de tu taller y verificá el acceso con el código que
                enviaremos por email.
              </p>
              <div className="flex flex-col gap-3">
                {error && <Alert severity="error">{error}</Alert>}
                <TextField
                  label="Nombre"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  autoComplete="name"
                  required
                  fullWidth
                  size="small"
                  autoFocus
                  disabled={otpVisible}
                />
                <TextField
                  label="Nombre del Negocio"
                  value={businessName}
                  onChange={(e) => setBusinessName(e.target.value)}
                  autoComplete="organization"
                  fullWidth
                  size="small"
                  disabled={otpVisible}
                />
                <TextField
                  label="Email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="email"
                  required
                  fullWidth
                  size="small"
                  disabled={otpVisible}
                />
                <TextField
                  label="Contraseña"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="new-password"
                  required
                  fullWidth
                  size="small"
                  helperText="Mínimo 8 caracteres."
                  inputProps={{ minLength: 8 }}
                  disabled={otpVisible}
                />
              </div>
            </section>

            <section className="card min-w-0 rounded-xl border border-line bg-snow p-5">
              <p className="brand-ink mb-1.5 font-mono text-[0.6875rem] font-medium uppercase tracking-widest">
                02 · Personalización
              </p>
              <h3 className="mb-1 text-[1.375rem] font-semibold leading-tight">
                Marca y preferencias
              </h3>
              <p className="mb-4 text-xs leading-relaxed text-slate">
                El color que elijas se aplica a tu panel desde el primer ingreso.
              </p>
              <div className="flex flex-col gap-4">
                <BrandColorPicker
                  value={primaryColor}
                  onChange={setPrimaryColor}
                  label="Color de tu panel"
                  helperText="Es el color de los botones, las gráficas y la navegación."
                />
                <FormControl fullWidth required>
                  <InputLabel htmlFor="register-currency">Moneda</InputLabel>
                  <Select
                    native
                    size="small"
                    label="Moneda"
                    value={currency}
                    onChange={(e) => setCurrency(e.target.value as Currency)}
                    inputProps={{ id: 'register-currency' }}
                    disabled={otpVisible}
                  >
                    {CURRENCY_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </Select>
                </FormControl>
                <FormControl fullWidth>
                  <InputLabel htmlFor="register-language">Idioma</InputLabel>
                  <Select
                    native
                    size="small"
                    label="Idioma"
                    value={language}
                    onChange={(e) => setLanguage(e.target.value as (typeof LANGUAGE_OPTIONS)[number])}
                    inputProps={{ id: 'register-language' }}
                    disabled={otpVisible}
                  >
                    {LANGUAGE_OPTIONS.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </Select>
                </FormControl>
              </div>
            </section>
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
              {otpVisible ? 'Cuenta creada' : loading ? 'Creando cuenta...' : 'Crear cuenta'}
            </Button>
            {!otpVisible && (
              <Button component={Link} href="/login" variant="text" className="!rounded-lg">
                Ya tengo cuenta: iniciar sesión
              </Button>
            )}
            </div>
          </form>

          {otpVisible && (
            <div className="auth-step-enter mt-4 min-w-0 transform-gpu">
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
      </main>
    </div>
  );
}
