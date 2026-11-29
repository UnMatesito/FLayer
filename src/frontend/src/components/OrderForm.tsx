'use client';

import { useState, useMemo, type Dispatch, type SetStateAction } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  TextField, Button, RadioGroup,
  FormControlLabel, Radio, Alert, CircularProgress,
  FormControl, FormLabel, Checkbox,
} from '@mui/material';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  ApiResponseError, createPublicOrder, createPublicOrderWithAttachments, fetchPublicProducts,
  DELIVERY_TYPE_OPTIONS, REFERRAL_OPTIONS,
  type DeliveryType, type LineItem, type OrderCategory, type OrderPayload, type ReferralSource,
} from '@/app/api';
import ProductSelector from '@/components/ProductSelector';
import { FlayerLogo } from '@/components/FlayerLogo';
import ModelLinkFields, { getModelLinks, isValidModelLink } from '@/components/ModelLinkFields';

function isInvalidStoreToken(error: unknown) {
  return error instanceof ApiResponseError && error.status === 404 && error.message === 'Invalid store token';
}

type AttachmentInputProps = {
  id: string;
  label: string;
  accept: string;
  files: File[];
  setFiles: Dispatch<SetStateAction<File[]>>;
};

function AttachmentInput({ id, label, accept, files, setFiles }: AttachmentInputProps) {
  return (
    <div className="flex flex-col gap-1">
      <input
        id={id}
        className="peer sr-only"
        type="file"
        multiple
        accept={accept}
        onChange={(event) => {
          const selected = Array.from(event.currentTarget.files ?? []);
          setFiles((previous) => [...previous, ...selected]);
          event.currentTarget.value = '';
        }}
      />
      <label
        className="w-fit cursor-pointer rounded border border-line px-2 py-1 text-sm font-medium text-slate hover:border-primary peer-focus-visible:outline-2 peer-focus-visible:outline-primary"
        htmlFor={id}
      >
        {label}
      </label>
      {files.length > 0 && (
        <ul className="flex flex-col gap-1 text-sm text-slate">
          {files.map((file, index) => (
            <li key={`${file.name}-${index}`} className="flex items-center justify-between gap-2">
              <span className="min-w-0 break-all">{file.name}</span>
              <button
                aria-label={`Quitar ${file.name}`}
                className="shrink-0 rounded px-1 py-1 text-primary hover:underline"
                onClick={() => setFiles((previous) => previous.filter((_, position) => position !== index))}
                type="button"
              >
                Quitar
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function OrderForm() {
  const searchParams = useSearchParams();
  const token = searchParams.get('token') || undefined;

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [orderCategory, setOrderCategory] = useState<'' | OrderCategory>('');
  const [needsPrinting, setNeedsPrinting] = useState(true);
  const [needsModelling, setNeedsModelling] = useState(false);
  const [dimensions, setDimensions] = useState('');
  const [deliveryType, setDeliveryType] = useState<'' | DeliveryType>('');
  const [neededByDate, setNeededByDate] = useState('');
  const [referralSource, setReferralSource] = useState<'' | ReferralSource>('');
  const [modelFiles, setModelFiles] = useState<File[]>([]);
  const [referenceImages, setReferenceImages] = useState<File[]>([]);
  const [description, setDescription] = useState('');
  const [lineItems, setLineItems] = useState<LineItem[]>([]);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const productsQuery = useQuery({
    queryKey: ['public-products', token],
    queryFn: () => fetchPublicProducts(token),
    enabled: Boolean(token),
    retry: (failureCount, error) => !isInvalidStoreToken(error) && failureCount < 3,
  });

  const descriptionText = useMemo(() => {
    if (orderCategory === 'product') {
      if (lineItems.length === 0) return '';
      const items = lineItems.map((item) => `${item.quantity}x ${item.name}`).join(', ');
      const desc = description.trim();
      return desc ? `${items} — ${desc}` : items;
    }
    return description.trim();
  }, [orderCategory, lineItems, description]);

  const workType = useMemo(() => {
    if (orderCategory === 'product') return 'product' as const;
    return needsPrinting ? ('impresion_3d' as const) : ('diseno_3d' as const);
  }, [orderCategory, needsPrinting]);

  const addProduct = (product: { id: string; name: string; price: number; stock_quantity: number }) => {
    setLineItems((prev) => {
      const existing = prev.find((item) => item.product_id === product.id);
      if (existing) {
        return prev.map((item) =>
          item.product_id === product.id
            ? { ...item, quantity: Math.min(item.quantity + 1, product.stock_quantity) }
            : item
        );
      }
      return [...prev, { product_id: product.id, name: product.name, quantity: 1, unit_price: product.price }];
    });
  };

  const updateQuantity = (productId: string, quantity: number, maxStock: number) => {
    setLineItems((prev) =>
      prev.map((item) =>
        item.product_id === productId
          ? { ...item, quantity: Math.max(1, Math.min(quantity, maxStock)) }
          : item
      ).filter((item) => item.quantity > 0)
    );
  };

  const removeProduct = (productId: string) => {
    setLineItems((prev) => prev.filter((item) => item.product_id !== productId));
  };

  const selectedIds = new Set(lineItems.map((item) => item.product_id));

  const mutation = useMutation({
    mutationFn: ({ payload, models, images }: { payload: OrderPayload; models: File[]; images: File[] }) =>
      models.length || images.length
        ? createPublicOrderWithAttachments(payload, models, images)
        : createPublicOrder(payload),
  });

  const handleCategoryChange = (value: OrderCategory) => {
    setOrderCategory(value);
    setSubmitError(null);
    if (value === 'product') {
      setLineItems([]);
      setModelFiles([]);
      setReferenceImages([]);
    } else {
      setNeedsPrinting(true);
      setNeedsModelling(false);
    }
  };

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (productsQuery.isLoading) return;
    if (!orderCategory) {
      setSubmitError('Elegí una categoría para continuar.');
      return;
    }
    if (orderCategory === 'print' && !needsPrinting && !needsModelling) {
      setSubmitError('Seleccioná al menos un servicio de impresión.');
      return;
    }
    if (!deliveryType) {
      setSubmitError('Elegí el tipo de entrega.');
      return;
    }
    if (!referralSource) {
      setSubmitError('Respondé dónde nos conociste.');
      return;
    }
    const modelLinks = getModelLinks(e.currentTarget);
    if (modelLinks.some((link) => !isValidModelLink(link))) {
      setSubmitError('Ingresá enlaces al modelo HTTP(S) válidos de hasta 2048 caracteres.');
      return;
    }
    const selected = [...modelFiles, ...referenceImages];
    const validExtension = (file: File, allowed: string[]) =>
      allowed.some((extension) => file.name.toLowerCase().endsWith(extension));
    if (modelFiles.some((file) => !validExtension(file, ['.stl', '.3mf', '.obj'])) ||
        referenceImages.some((file) => !validExtension(file, ['.jpg', '.jpeg', '.png', '.webp'])) ||
        selected.some((file) => file.size === 0)) {
      setSubmitError('Revisá el formato de los archivos; no se admiten archivos vacíos.');
      return;
    }
    if (selected.length > 10 || referenceImages.some((file) => file.size > 10 * 1024 * 1024) ||
        selected.reduce((sum, file) => sum + file.size, 0) > 200 * 1024 * 1024) {
      setSubmitError('Máximo 10 archivos; imágenes de hasta 10 MB y 200 MB en total.');
      return;
    }

    setSubmitError(null);
    mutation.mutate({ payload: {
      customer: { name: name.trim(), email, phone },
      work_type: workType,
      description: descriptionText,
      token,
      line_items: lineItems.length > 0 ? lineItems : undefined,
      order_category: orderCategory,
      needs_3d_printing: orderCategory === 'print' && needsPrinting,
      needs_3d_modelling: orderCategory === 'print' && needsModelling,
      dimensions: dimensions.trim() || null,
      type_of_delivery: deliveryType,
      model_links: modelLinks,
      needed_by_date: neededByDate || null,
      referral_source: referralSource,
    }, models: modelFiles, images: referenceImages });
  };

  const resetForm = () => {
    setName('');
    setEmail('');
    setPhone('');
    setOrderCategory('');
    setNeedsPrinting(true);
    setNeedsModelling(false);
    setDimensions('');
    setDeliveryType('');
    setNeededByDate('');
    setReferralSource('');
    setModelFiles([]);
    setReferenceImages([]);
    setDescription('');
    setLineItems([]);
    setSubmitError(null);
    mutation.reset();
  };

  const totalAmount = useMemo(
    () => lineItems.reduce((sum, item) => sum + item.quantity * item.unit_price, 0),
    [lineItems]
  );

  if (!token) {
    return (
      <div className="mx-auto max-w-[56.25rem] p-4">
        <div className="card rounded-lg border border-line bg-snow p-6 sm:p-8">
          <FlayerLogo size={28} />
          <p className="mb-2 mt-4 font-mono text-xs font-medium uppercase tracking-widest text-primary">
            Enlace privado
          </p>
          <h1 className="text-[1.5rem] font-semibold tracking-tight">
            Este formulario se comparte de forma privada
          </h1>
          <p className="mt-3 max-w-md text-sm leading-relaxed text-slate">
            El taller comparte el formulario de pedido con sus clientes mediante
            un enlace con token. Si llegaste aquí sin ese enlace, pídele al
            taller el enlace para realizar tu pedido.
          </p>
        </div>
      </div>
    );
  }

  if (mutation.isSuccess) {
    return (
      <div className="mx-auto max-w-[56.25rem] p-4">
        <Alert severity="success" sx={{ mb: 2 }}>
          ¡Pedido recibido! Te contactaremos pronto.
        </Alert>
        <Button variant="outlined" onClick={resetForm}>Nuevo Pedido</Button>
      </div>
    );
  }

  if (isInvalidStoreToken(productsQuery.error) || isInvalidStoreToken(mutation.error)) {
    return (
      <div className="mx-auto max-w-[56.25rem] p-4">
        <Alert severity="warning">
          Este enlace de pedido ya no es válido. Pedile al taller un enlace nuevo.
        </Alert>
      </div>
    );
  }

  return (
    <form className="mx-auto max-w-[56.25rem] p-4" onSubmit={handleSubmit}>
      <h1 className="mb-2 text-[2.125rem] font-semibold">
        Solicitar Pedido
      </h1>

      <div className="flex flex-col gap-3">
        <TextField label="Nombre" value={name} onChange={(e) => setName(e.target.value)} required fullWidth />
        <TextField label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required fullWidth />
        <TextField label="Teléfono" value={phone} onChange={(e) => setPhone(e.target.value)} fullWidth />

        <FormControl>
          <FormLabel>Categoría</FormLabel>
          <RadioGroup value={orderCategory} onChange={(e) => handleCategoryChange(e.target.value as OrderCategory)}>
            <FormControlLabel value="print" control={<Radio />} label="Impresión" />
            <FormControlLabel value="product" control={<Radio />} label="Producto" />
          </RadioGroup>
        </FormControl>

        {orderCategory === 'print' && (
          <FormControl>
            <FormLabel>Servicios de impresión</FormLabel>
            <RadioGroup aria-label="Servicios de impresión">
              <FormControlLabel
                control={<Checkbox checked={needsPrinting} onChange={(e) => setNeedsPrinting(e.target.checked)} />}
                label="3d printing"
              />
              <FormControlLabel
                control={<Checkbox checked={needsModelling} onChange={(e) => setNeedsModelling(e.target.checked)} />}
                label="3d modelling"
              />
            </RadioGroup>
          </FormControl>
        )}

        {orderCategory && (
          <>
            {orderCategory === 'product' ? (
              <>
                {productsQuery.isLoading ? (
                  <div className="flex justify-center p-4">
                    <CircularProgress />
                  </div>
                ) : productsQuery.isError ? (
                  <Alert severity="error">Error al cargar productos. Intenta de nuevo.</Alert>
                ) : productsQuery.data && productsQuery.data.length > 0 ? (
                  <ProductSelector
                    products={productsQuery.data}
                    lineItems={lineItems}
                    selectedIds={selectedIds}
                    onAdd={addProduct}
                    onUpdateQuantity={updateQuantity}
                    onRemove={removeProduct}
                  />
                ) : (
                  <Alert severity="info">No hay productos disponibles en este momento.</Alert>
                )}

                {lineItems.length > 0 && (
                  <Alert severity="info" icon={false}>
                    <p className="text-sm font-semibold text-slate">Resumen del pedido:</p>
                    {lineItems.map((item) => (
                      <p key={item.product_id} className="text-sm text-slate">
                        {item.quantity}× {item.name} — ${(item.quantity * item.unit_price).toFixed(2)}
                      </p>
                    ))}
                    <p className="mt-0.5 text-sm font-bold text-slate">
                      Total: ${totalAmount.toFixed(2)}
                    </p>
                  </Alert>
                )}

                <TextField
                  label="Notas adicionales"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  multiline
                  rows={2}
                  fullWidth
                />
              </>
            ) : (
              <TextField
                label="Descripción"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                required
                multiline
                rows={4}
                fullWidth
              />
            )}

            <TextField
              label="Dimensions"
              value={dimensions}
              onChange={(e) => setDimensions(e.target.value)}
              helperText="largo x ancho x alto en mm (De la pieza mas grande)"
              fullWidth
            />

            <TextField
              label="¿Cuándo lo necesitás?"
              type="date"
              value={neededByDate}
              onChange={(e) => setNeededByDate(e.target.value)}
              slotProps={{ inputLabel: { shrink: true } }}
              fullWidth
            />

            {orderCategory === 'print' && (
              <section className="flex flex-col gap-2" aria-label="Referencias para impresión">
                <ModelLinkFields />
                <AttachmentInput id="model-files" label="Archivos del modelo (opcional)"
                  accept=".stl,.3mf,.obj" files={modelFiles} setFiles={setModelFiles} />
                <AttachmentInput id="reference-images" label="Imágenes de referencia (opcional)"
                  accept=".jpg,.jpeg,.png,.webp" files={referenceImages} setFiles={setReferenceImages} />
              </section>
            )}

            <FormControl>
              <FormLabel>Type of Delivery</FormLabel>
              <RadioGroup value={deliveryType} onChange={(e) => setDeliveryType(e.target.value as DeliveryType)}>
                {DELIVERY_TYPE_OPTIONS.map((opt) => (
                  <FormControlLabel key={opt.value} value={opt.value} control={<Radio />} label={opt.label} />
                ))}
              </RadioGroup>
            </FormControl>

            <FormControl required>
              <FormLabel>¿Dónde nos conociste?</FormLabel>
              <RadioGroup value={referralSource} onChange={(e) => setReferralSource(e.target.value as ReferralSource)}>
                {REFERRAL_OPTIONS.map((option) => (
                  <FormControlLabel key={option.value} value={option.value} control={<Radio />} label={option.label} />
                ))}
              </RadioGroup>
            </FormControl>
          </>
        )}

        {submitError && (
          <Alert severity="error">{submitError}</Alert>
        )}

        {mutation.isError && (
          <Alert severity="error">
            {mutation.error instanceof Error ? mutation.error.message : 'Error al crear el pedido'}
          </Alert>
        )}

        <Button type="submit" variant="contained" size="large" disabled={productsQuery.isLoading || mutation.isPending}
          startIcon={mutation.isPending ? <CircularProgress size={20} /> : undefined}>
          {mutation.isPending ? 'Enviando...' : 'Enviar Pedido'}
        </Button>
      </div>
    </form>
  );
}
