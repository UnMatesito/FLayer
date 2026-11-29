import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@mui/material/styles';
import OrderForm from '@/components/OrderForm';
import InternalOrderForm from '@/components/InternalOrderForm';
import { buildTheme } from '@/app/theme';
import type { OrderPayload } from '@/app/api';
import * as api from '@/app/api';

vi.mock('next/navigation', () => ({
  useSearchParams: () => ({
    get: (key: string) => (key === 'token' ? 'tok-123' : null),
  }),
}));

vi.mock('@/app/api', async (importOriginal) => {
  const actual = await importOriginal<typeof api>();
  return {
    ...actual,
    createPublicOrder: vi.fn(),
    createPublicOrderWithAttachments: vi.fn(),
    createInternalOrder: vi.fn(),
    fetchProducts: vi.fn(),
    fetchPublicProducts: vi.fn(),
  };
});

function renderForm(form = <OrderForm />) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <ThemeProvider theme={buildTheme(null)}>
        {form}
      </ThemeProvider>
    </QueryClientProvider>,
  );
}

function sentPayload(): OrderPayload {
  return vi.mocked(api.createPublicOrder).mock.calls[0][0] as OrderPayload;
}

const printRadio = () => screen.getByRole('radio', { name: 'Impresión' });
const productRadio = () => screen.getByRole('radio', { name: 'Producto' });
const printingCheckbox = () => screen.getByRole('checkbox', { name: '3d printing' }) as HTMLInputElement;
const modellingCheckbox = () => screen.getByRole('checkbox', { name: '3d modelling' }) as HTMLInputElement;

async function selectPrintAndFillBase(user: ReturnType<typeof userEvent.setup>) {
  await user.click(printRadio());
  await user.click(screen.getByRole('radio', { name: 'Presencial acordado' }));
  await user.type(screen.getByRole('textbox', { name: 'Nombre' }), 'Cliente');
  await user.type(screen.getByRole('textbox', { name: 'Email' }), 'c@example.com');
  await user.type(screen.getByRole('textbox', { name: 'Descripción' }), 'Pieza de prueba');
  await user.type(screen.getByRole('textbox', { name: 'Dimensions' }), '100 x 50 x 20');
  await user.click(screen.getByRole('radio', { name: 'Instagram' }));
}

async function enterModelLinks(user: ReturnType<typeof userEvent.setup>) {
  const links = ['https://example.com/first', 'https://example.com/second'];
  const add = screen.getByRole('button', { name: 'Agregar enlace' });
  await user.type(screen.getByRole('textbox', { name: 'Enlace al modelo (opcional)' }), links[0]);
  await user.click(add);
  await user.type(
    screen.getByRole('textbox', { name: 'Enlace al modelo 2 (opcional)' }),
    'https://example.com/remove',
  );
  await user.click(add);
  await user.type(screen.getByRole('textbox', { name: 'Enlace al modelo 3 (opcional)' }), links[1]);
  await user.click(screen.getByRole('button', { name: 'Quitar enlace al modelo 2' }));
  expect(screen.getByRole('textbox', { name: 'Enlace al modelo 2 (opcional)' })).toHaveProperty('value', links[1]);
  await user.click(add);
  expect(screen.getByRole('textbox', { name: 'Enlace al modelo 3 (opcional)' })).toHaveProperty('value', '');
  return links;
}

describe('OrderForm (create_order R8-R17, R24)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.fetchPublicProducts).mockResolvedValue([]);
    vi.mocked(api.createPublicOrder).mockResolvedValue({} as never);
    vi.mocked(api.createPublicOrderWithAttachments).mockResolvedValue({} as never);
    vi.mocked(api.createInternalOrder).mockResolvedValue({} as never);
    vi.mocked(api.fetchProducts).mockResolvedValue([]);
  });

  it('R8 order category selector exposes exactly print and product options', () => {
    renderForm();
    const radios = screen.getAllByRole('radio');
    expect(radios).toHaveLength(2);
    expect(screen.getByRole('radio', { name: 'Impresión' })).toBeTruthy();
    expect(screen.getByRole('radio', { name: 'Producto' })).toBeTruthy();
  });

  it('shows an invalid link warning before the customer starts an order', async () => {
    vi.mocked(api.fetchPublicProducts).mockRejectedValue(new api.ApiResponseError('Invalid store token', 404));

    renderForm();

    expect(await screen.findByText('Este enlace de pedido ya no es válido. Pedile al taller un enlace nuevo.')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Enviar Pedido' })).toBeNull();
    expect(api.fetchPublicProducts).toHaveBeenCalledTimes(1);
  });

  it.each(['JSON', 'multipart'])('warns if the link expires during a %s order', async (format) => {
    const user = userEvent.setup();
    const create = format === 'JSON' ? api.createPublicOrder : api.createPublicOrderWithAttachments;
    vi.mocked(create).mockRejectedValueOnce(new api.ApiResponseError('Invalid store token', 404));

    renderForm();
    await selectPrintAndFillBase(user);
    if (format === 'multipart') {
      await user.upload(screen.getByLabelText('Archivos del modelo (opcional)'), new File(['v 0 0 0'], 'piece.obj'));
    }
    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));

    expect(await screen.findByText('Este enlace de pedido ya no es válido. Pedile al taller un enlace nuevo.')).toBeTruthy();
    expect(create).toHaveBeenCalledTimes(1);
  });

  it('R9 category-specific detail inputs are hidden until a category is selected', () => {
    renderForm();
    expect(screen.queryByLabelText('Dimensions')).toBeNull();
    expect(screen.queryByRole('checkbox', { name: '3d printing' })).toBeNull();
    expect(screen.queryByRole('radio', { name: 'Presencial acordado' })).toBeNull();
  });

  it('R10 submitting without a category is rejected on the client and the API is not called', async () => {
    const user = userEvent.setup();
    renderForm();

    await user.type(screen.getByRole('textbox', { name: 'Nombre' }), 'Cliente');
    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'c@example.com');
    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));

    await waitFor(() => expect(screen.getByText('Elegí una categoría para continuar.')).toBeTruthy());
    expect(api.createPublicOrder).not.toHaveBeenCalled();
  });

  it('R24+R11 selecting print shows both service checkboxes with 3d printing checked by default', async () => {
    const user = userEvent.setup();
    renderForm();

    await user.click(printRadio());

    expect(printingCheckbox().checked).toBe(true);
    expect(modellingCheckbox().checked).toBe(false);
  });

  it('R12 selecting product hides the print service checkboxes and loads products', async () => {
    const user = userEvent.setup();
    renderForm();

    await user.click(productRadio());

    expect(screen.queryByRole('checkbox', { name: '3d printing' })).toBeNull();
    expect(screen.queryByRole('checkbox', { name: '3d modelling' })).toBeNull();
    expect(api.fetchPublicProducts).toHaveBeenCalled();
  });

  it('R13 print order with no service selected is rejected on the client and the API is not called', async () => {
    const user = userEvent.setup();
    renderForm();

    await user.click(printRadio());
    await user.click(printingCheckbox());

    expect(printingCheckbox().checked).toBe(false);
    fireEvent.submit(screen.getByRole('button', { name: 'Enviar Pedido' }).closest('form')!);

    await waitFor(() => expect(screen.getByText('Seleccioná al menos un servicio de impresión.')).toBeTruthy());
    expect(api.createPublicOrder).not.toHaveBeenCalled();
  });

  it('R14 shows the exact dimensions helper text for print orders', async () => {
    const user = userEvent.setup();
    renderForm();

    await user.click(printRadio());

    expect(screen.getByText('largo x ancho x alto en mm (De la pieza mas grande)')).toBeTruthy();
  });

  it('R16 the type of delivery selector offers Presencial acordado and Delivery', async () => {
    const user = userEvent.setup();
    renderForm();

    await user.click(printRadio());

    expect(screen.getByRole('radio', { name: 'Presencial acordado' })).toBeTruthy();
    expect(screen.getByRole('radio', { name: 'Delivery' })).toBeTruthy();
    expect(screen.getByRole('radio', { name: 'Lo paso a buscar' })).toBeTruthy();
  });

  it('R17 submitting without a delivery type is rejected on the client and the API is not called', async () => {
    const user = userEvent.setup();
    renderForm();

    await user.click(printRadio());
    await user.type(screen.getByRole('textbox', { name: 'Nombre' }), 'Cliente');
    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'c@example.com');
    await user.type(screen.getByRole('textbox', { name: 'Descripción' }), 'Pieza de prueba');

    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));

    await waitFor(() => expect(screen.getByText('Elegí el tipo de entrega.')).toBeTruthy());
    expect(api.createPublicOrder).not.toHaveBeenCalled();
  });

  it('R15 submits the new intake fields for a print order with 3d printing', async () => {
    const user = userEvent.setup();
    renderForm();

    await user.click(printRadio());
    await user.click(screen.getByRole('radio', { name: 'Delivery' }));
    await user.type(screen.getByRole('textbox', { name: 'Nombre' }), 'Cliente');
    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'c@example.com');
    await user.type(screen.getByRole('textbox', { name: 'Descripción' }), 'Pieza de prueba');
    await user.type(screen.getByRole('textbox', { name: 'Dimensions' }), '100 x 50 x 20');
    await user.click(screen.getByRole('radio', { name: 'Instagram' }));

    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));

    await waitFor(() => expect(api.createPublicOrder).toHaveBeenCalled());
    const payload = sentPayload();
    expect(payload.order_category).toBe('print');
    expect(payload.needs_3d_printing).toBe(true);
    expect(payload.needs_3d_modelling).toBe(false);
    expect(payload.dimensions).toBe('100 x 50 x 20');
    expect(payload.type_of_delivery).toBe('Delivery');
    expect(payload.work_type).toBe('impresion_3d');
  });

  it('R24 print order with only 3d modelling derives work_type diseno_3d', async () => {
    const user = userEvent.setup();
    renderForm();

    await user.click(printRadio());
    await user.click(printingCheckbox());
    await user.click(modellingCheckbox());
    await user.click(screen.getByRole('radio', { name: 'Delivery' }));
    await user.type(screen.getByRole('textbox', { name: 'Nombre' }), 'Cliente');
    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'c@example.com');
    await user.type(screen.getByRole('textbox', { name: 'Descripción' }), 'Modelado de prueba');
    await user.click(screen.getByRole('radio', { name: 'Instagram' }));

    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));

    await waitFor(() => expect(api.createPublicOrder).toHaveBeenCalled());
    const payload = sentPayload();
    expect(payload.work_type).toBe('diseno_3d');
    expect(payload.needs_3d_printing).toBe(false);
    expect(payload.needs_3d_modelling).toBe(true);
  });

  it('submits optional print references, pickup, date and referral answer', async () => {
    const user = userEvent.setup();
    renderForm();
    await selectPrintAndFillBase(user);
    await user.click(screen.getByRole('radio', { name: 'Lo paso a buscar' }));
    await user.type(screen.getByRole('textbox', { name: 'Enlace al modelo (opcional)' }), 'https://example.com/model.stl');
    await user.type(screen.getByLabelText('¿Cuándo lo necesitás?'), '2026-12-15');
    await user.click(screen.getByRole('radio', { name: 'Recomendación' }));
    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));
    await waitFor(() => expect(api.createPublicOrder).toHaveBeenCalled());
    expect(sentPayload()).toMatchObject({
      model_links: ['https://example.com/model.stl'], needed_by_date: '2026-12-15',
      type_of_delivery: 'Lo paso a buscar', referral_source: 'recommendation',
    });
  });

  it('uses multipart only for selected uploads and keeps fields after an error', async () => {
    const user = userEvent.setup();
    vi.mocked(api.createPublicOrderWithAttachments).mockRejectedValueOnce(new Error('Subida fallida'));
    renderForm();
    await selectPrintAndFillBase(user);
    const modelLinks = await enterModelLinks(user);
    const model = new File(['v 0 0 0'], 'piece.obj', { type: 'model/obj' });
    await user.upload(screen.getByLabelText('Archivos del modelo (opcional)'), model);
    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));
    await waitFor(() => expect(api.createPublicOrderWithAttachments).toHaveBeenCalledWith(
      expect.objectContaining({ model_links: modelLinks }), [model], [],
    ));
    expect(api.createPublicOrder).not.toHaveBeenCalled();
    expect(screen.getByRole('textbox', { name: 'Nombre' })).toHaveProperty('value', 'Cliente');
    expect(await screen.findByText('Subida fallida')).toBeTruthy();
  });

  it('R51 and R52 send retained links on the public JSON form', async () => {
    const user = userEvent.setup();
    renderForm();
    await selectPrintAndFillBase(user);
    const modelLinks = await enterModelLinks(user);
    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));
    await waitFor(() => expect(api.createPublicOrder).toHaveBeenCalledWith(
      expect.objectContaining({ model_links: modelLinks }),
    ));
  });

  it('R51 and R52 send retained links on the internal form', async () => {
    const user = userEvent.setup();
    renderForm(<InternalOrderForm />);
    await user.click(productRadio());
    expect(screen.queryByRole('button', { name: 'Agregar enlace' })).toBeNull();
    await user.click(printRadio());
    await user.type(screen.getByRole('textbox', { name: 'Nombre' }), 'Cliente');
    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'c@example.com');
    await user.type(screen.getByRole('textbox', { name: 'Descripción' }), 'Pieza de prueba');
    await user.click(screen.getByRole('radio', { name: 'Presencial acordado' }));
    const modelLinks = await enterModelLinks(user);
    await user.click(screen.getByRole('button', { name: 'Crear Pedido' }));
    await waitFor(() => expect(api.createInternalOrder).toHaveBeenCalledWith(
      expect.objectContaining({ model_links: modelLinks }),
    ));
  });

  it('R26 keeps files from successive selections and submits only the retained attachments', async () => {
    const user = userEvent.setup();
    renderForm();
    await selectPrintAndFillBase(user);
    const firstModel = new File(['v 0 0 0'], 'first.obj', { type: 'model/obj' });
    const secondModel = new File(['v 1 0 0'], 'second.obj', { type: 'model/obj' });
    const removedModel = new File(['v 0 1 0'], 'removed.obj', { type: 'model/obj' });
    const firstImage = new File(['image1'], 'first.png', { type: 'image/png' });
    const secondImage = new File(['image2'], 'second.jpg', { type: 'image/jpeg' });
    const removedImage = new File(['image3'], 'removed.webp', { type: 'image/webp' });
    const models = screen.getByLabelText('Archivos del modelo (opcional)');
    const images = screen.getByLabelText('Imágenes de referencia (opcional)');

    await user.upload(models, [firstModel, removedModel]);
    await user.upload(models, secondModel);
    await user.upload(images, [firstImage, removedImage]);
    await user.upload(images, secondImage);
    expect(screen.getByText(firstModel.name)).toBeTruthy();
    expect(screen.getByText(firstImage.name)).toBeTruthy();
    await user.click(screen.getByRole('button', { name: 'Quitar removed.obj' }));
    await user.click(screen.getByRole('button', { name: 'Quitar removed.webp' }));
    expect(screen.queryByText(removedModel.name)).toBeNull();
    expect(screen.queryByText(removedImage.name)).toBeNull();

    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));
    await waitFor(() => expect(api.createPublicOrderWithAttachments).toHaveBeenCalledWith(
      expect.objectContaining({ order_category: 'print' }),
      [firstModel, secondModel],
      [firstImage, secondImage],
    ));
  });

  it('requires a referral answer before sending the public order', async () => {
    const user = userEvent.setup();
    renderForm();
    await user.click(printRadio());
    await user.click(screen.getByRole('radio', { name: 'Delivery' }));
    await user.type(screen.getByRole('textbox', { name: 'Nombre' }), 'Cliente');
    await user.type(screen.getByRole('textbox', { name: 'Email' }), 'c@example.com');
    await user.type(screen.getByRole('textbox', { name: 'Descripción' }), 'Pieza');
    await user.click(screen.getByRole('button', { name: 'Enviar Pedido' }));
    expect(screen.getByText('Respondé dónde nos conociste.')).toBeTruthy();
    expect(api.createPublicOrder).not.toHaveBeenCalled();
  });

  it('shows exactly the seven approved referral choices for product orders', async () => {
    const user = userEvent.setup();
    renderForm();
    await user.click(productRadio());
    const labels = ['Instagram', 'Facebook', 'Google', 'Recomendación', 'Pasé por el local', 'Otro', 'No recuerdo'];
    labels.forEach((label) => expect(screen.getByRole('radio', { name: label })).toBeTruthy());
    expect(screen.queryByRole('textbox', { name: 'Enlace al modelo (opcional)' })).toBeNull();
    expect(screen.queryByLabelText('Archivos del modelo (opcional)')).toBeNull();
    expect(screen.queryByLabelText('Imágenes de referencia (opcional)')).toBeNull();
  });
});
