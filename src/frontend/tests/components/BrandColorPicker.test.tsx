import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ThemeProvider } from '@mui/material/styles';
import { buildTheme } from '@/app/theme';
import BrandColorPicker from '@/components/BrandColorPicker';

function renderPicker(props: Partial<React.ComponentProps<typeof BrandColorPicker>> = {}) {
  const onChange = props.onChange ?? vi.fn();
  const view = render(
    <ThemeProvider theme={buildTheme(null)}>
      <BrandColorPicker value="#E66B2E" onChange={onChange} {...props} />
    </ThemeProvider>,
  );
  return { ...view, onChange };
}

describe('BrandColorPicker', () => {
  it('drops the default-option swatches and keeps the tonal square with the rgb strip', () => {
    const { container } = renderPicker();

    expect(container.querySelector('button[aria-pressed]')).toBeNull();
    expect(container.querySelector('.rcp-saturation')).not.toBeNull();
    expect(container.querySelector('.rcp-hue')).not.toBeNull();
    expect(container.querySelector('.rcp-alpha')).toBeNull();
  });

  it('normalizes a typed hex and rejects malformed input', async () => {
    const user = userEvent.setup();
    const { onChange } = renderPicker();
    const field = screen.getByLabelText('Color de acento en hexadecimal');

    await user.clear(field);
    await user.type(field, '#3b6ff6');
    expect(onChange).toHaveBeenLastCalledWith('#3B6FF6');

    await user.clear(field);
    await user.type(field, '#123');
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(screen.getByText('Usá un color de 6 dígitos, por ejemplo #E66B2E.')).toBeTruthy();
  });

  it('keeps the compact variant closed until the maker asks for the tonal square', async () => {
    const user = userEvent.setup();
    const { container } = renderPicker({ variant: 'compact' });

    const toggle = screen.getByRole('button', { name: 'Ajustar el tono exacto' });
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(container.querySelector('.rcp-saturation')).toBeNull();
    expect(container.querySelector('.rcp-hue')).toBeNull();

    await user.click(toggle);

    expect(screen.getByRole('button', { name: 'Ocultar el tono' }).getAttribute('aria-expanded')).toBe('true');
    expect(container.querySelector('.rcp-saturation')).not.toBeNull();
    expect(container.querySelector('.rcp-hue')).not.toBeNull();
  });

  it('restores the product default only through the explicit reset control', async () => {
    const user = userEvent.setup();
    const onReset = vi.fn();
    renderPicker({ onReset });

    await user.click(screen.getByRole('button', { name: 'Usar el color por defecto' }));

    expect(onReset).toHaveBeenCalledTimes(1);
  });

  it('previews the chosen color on real UI surfaces', () => {
    const { container } = renderPicker({ value: '#3B6FF6' });

    expect(container.textContent).toContain('#3B6FF6');
    expect(container.querySelector('span[style*="background-color: rgb(59, 111, 246)"]')).not.toBeNull();
  });
});
