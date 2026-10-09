'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Alert, Button, TextField } from '@mui/material';
import type { ButtonProps } from '@mui/material';
import { sendOtp } from './api';
import { useAuth } from './auth-context';

interface OtpCardProps {
  accentSx?: ButtonProps['sx'];
  autoFocus?: boolean;
  className?: string;
  email?: string;
}

export default function OtpCard({ accentSx, autoFocus = true, className = '', email }: OtpCardProps) {
  const { verifyOtp } = useAuth();
  const router = useRouter();
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await verifyOtp(code);
      router.push('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification failed');
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    setError('');
    setMessage('');
    try {
      await sendOtp();
      setMessage('Código reenviado');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resend');
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className={`card min-w-0 rounded-xl border border-line bg-snow p-5 ${className}`}
      data-testid="otp-card"
    >
      <p className="brand-ink mb-1.5 font-mono text-[0.6875rem] font-medium uppercase tracking-widest">
        02 · Código por email
      </p>
      <h2 className="mb-1 text-[1.375rem] font-semibold leading-tight">Verificá el acceso</h2>
      <p className="mb-4 text-xs leading-relaxed text-slate">
        Ingresá el código de seis dígitos que enviamos{email ? ` a ${email}` : ' a tu correo'}.
      </p>
      <div className="flex flex-col gap-3">
        {error && <Alert severity="error">{error}</Alert>}
        {message && <Alert severity="success">{message}</Alert>}
        <TextField
          label="Código"
          value={code}
          onChange={(e) => setCode(e.target.value)}
          required
          fullWidth
          size="small"
          autoFocus={autoFocus}
          autoComplete="one-time-code"
          inputProps={{ maxLength: 6, pattern: '[0-9]*', inputMode: 'numeric' }}
          placeholder="123456"
        />
        <Button
          type="submit"
          variant="contained"
          size="medium"
          disabled={loading || code.length !== 6}
          className="!rounded-lg"
          sx={accentSx}
        >
          {loading ? 'Verificando...' : 'Verificar código'}
        </Button>
        <Button variant="text" onClick={handleResend} disabled={loading} className="!rounded-lg">
          Reenviar código
        </Button>
      </div>
    </form>
  );
}
