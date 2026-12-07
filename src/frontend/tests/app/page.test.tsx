import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import HomePage from '@/app/page';

describe('HomePage', () => {
  it('R12 exposes registration from the public landing page and preserves dashboard access', () => {
    render(<HomePage />);

    expect(screen.getAllByRole('link', { name: 'Crear cuenta' })[0]).toHaveProperty(
      'href',
      expect.stringContaining('/register'),
    );
    expect(screen.getByRole('link', { name: 'Acceso del taller' })).toHaveProperty(
      'href',
      expect.stringContaining('/dashboard'),
    );
    expect(screen.getByRole('link', { name: 'Abrir el dashboard' })).toHaveProperty(
      'href',
      expect.stringContaining('/dashboard'),
    );
  });

  it('R20 shows the nozzle and the extruded line from the shared print mark', () => {
    const { container } = render(<HomePage />);

    const nozzle = container.querySelector('svg path[fill-rule="evenodd"]');
    expect(nozzle).not.toBeNull();

    // the line: a solid bar with a rounded right end, in the brand color
    const line = container.querySelector('section > div[aria-hidden].rounded-r-full') as HTMLElement;
    expect(line).not.toBeNull();
    expect(line.classList.contains('bg-[var(--color-primary)]')).toBe(true);
  });
});
