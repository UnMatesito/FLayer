'use client';

import { useEffect, useState } from 'react';
import { Button, TextField } from '@mui/material';
import { ColorPicker, ColorService, useColor, type IColor } from 'react-color-palette';
import 'react-color-palette/css';
import { HEX_PATTERN, normalizeHex } from './brand-colors';
import { deriveAccent } from '@/app/theme';

export interface BrandColorPickerProps {
  value: string;
  onChange: (hex: string) => void;
  label?: string;
  helperText?: string;
  /** Compact keeps the drawer dense: the tonal square is revealed on demand. */
  variant?: 'full' | 'compact';
  onReset?: () => void;
  resetLabel?: string;
}

const DEFAULT_HEX = '#E66B2E';

function toColor(hex: string): IColor {
  return ColorService.convert('hex', hex);
}

export default function BrandColorPicker({
  value,
  onChange,
  label = 'Color de acento',
  helperText,
  variant = 'full',
  onReset,
  resetLabel = 'Usar el color por defecto',
}: BrandColorPickerProps) {
  const hex = HEX_PATTERN.test(value) ? value.toUpperCase() : DEFAULT_HEX;
  const [color, setColor] = useColor(hex);
  const [draft, setDraft] = useState(hex);
  const [showSpectrum, setShowSpectrum] = useState(variant === 'full');

  const emit = (next: IColor) => {
    setColor(next);
    const normalized = normalizeHex(next.hex) ?? next.hex.toUpperCase();
    setDraft(normalized);
    onChange(normalized);
  };

  useEffect(() => {
    setColor(toColor(hex));
    setDraft(hex);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  const draftError = draft.trim() !== '' && !HEX_PATTERN.test(draft.trim());

  const commitDraft = () => {
    const normalized = normalizeHex(draft);
    if (normalized) setColor(toColor(normalized));
    else setDraft(hex);
  };

  const accent = deriveAccent(hex);

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold">{label}</span>
        {onReset && (
          <Button size="small" onClick={onReset} sx={{ minWidth: 0, px: 1, fontSize: '0.78rem' }}>
            {resetLabel}
          </Button>
        )}
      </div>

      <div className="flex items-start gap-2">
        <span
          aria-hidden
          className="mt-0.5 h-8 w-8 shrink-0 rounded-md border border-line"
          style={{ backgroundColor: hex }}
        />
        <TextField
          value={draft}
          onChange={(e) => {
            const next = e.target.value;
            setDraft(next);
            const normalized = normalizeHex(next);
            if (normalized) {
              setColor(toColor(normalized));
              onChange(normalized);
            }
          }}
          onBlur={commitDraft}
          placeholder="#FF8400"
          size="small"
          error={draftError}
          helperText={draftError ? 'Usá un color de 6 dígitos, por ejemplo #E66B2E.' : helperText}
          fullWidth
          slotProps={{
            htmlInput: {
              className: 'font-mono uppercase',
              'aria-label': `${label} en hexadecimal`,
              maxLength: 7,
            },
          }}
        />
      </div>

      {variant === 'compact' && (
        <Button
          size="small"
          onClick={() => setShowSpectrum((open) => !open)}
          aria-expanded={showSpectrum}
          sx={{ alignSelf: 'flex-start', minWidth: 0, px: 1, fontSize: '0.78rem' }}
        >
          {showSpectrum ? 'Ocultar el tono' : 'Ajustar el tono exacto'}
        </Button>
      )}

      {(variant === 'full' || showSpectrum) && (
        <div className="brand-spectrum">
          <ColorPicker
            color={color}
            onChange={emit}
            onChangeComplete={emit}
            hideAlpha
            hideInput
            height={128}
          />
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 rounded-md border border-line bg-canvas px-2 py-1.5">
        <span
          className="flex h-7 shrink-0 items-center rounded-md px-2.5 text-xs font-semibold"
          style={{ backgroundColor: accent.main, color: accent.contrastText }}
        >
          Guardar
        </span>
        <span className="flex h-7 shrink-0 items-center gap-1.5 rounded-md bg-snow px-2 text-xs text-slate">
          <span className="h-2 w-4 shrink-0 rounded-full" style={{ backgroundColor: accent.main }} />
          En cola
        </span>
        <span className="min-w-0 font-mono text-xs" style={{ color: accent.dark }}>
          {hex}
        </span>
      </div>
    </div>
  );
}
