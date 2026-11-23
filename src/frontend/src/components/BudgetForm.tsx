'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import type { ReactNode } from 'react';
import {
  Button, TextField, IconButton, InputAdornment, Box,
  FormControl, InputLabel, Select, MenuItem, Switch, FormControlLabel,
  CircularProgress, Alert, Table, TableBody, TableCell, TableRow,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import DeleteIcon from '@mui/icons-material/Delete';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  fetchFilaments, createBudget, updateBudget, previewBudget, fetchPrinters,
  CURRENCY_OPTIONS, currencySymbol, MACHINE_DEFAULT_FALLBACKS, BUDGET_MARGIN_OPTIONS,
  type Currency,
  type BudgetMarginType, type BudgetResponse, type FilamentItemInput, type Filament, type Printer,
} from '@/app/api';
import { useAuth } from '@/app/auth-context';
import { normalizeApiError, normalizeBudgetMarginError } from '@/app/error-normalizer';
import RightDrawer from '@/components/RightDrawer';

interface FilamentItem {
  product_id: string | null;
  product_name: string | null;
  grams: number;
}

interface Props {
  open: boolean;
  onClose: () => void;
  orderId: string;
  existingBudget?: BudgetResponse | null;
  paymentCurrency?: Currency;
}

function itemKey(index: number) {
  return `item-${index}`;
}

function marginTypeFor(multiplier: number): BudgetMarginType {
  return BUDGET_MARGIN_OPTIONS.find((option) => option.multiplier === multiplier)?.value ?? 'custom';
}

function BudgetSection({
  step,
  title,
  description,
  children,
}: {
  step: number;
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-md border border-line bg-snow p-3">
      <div className="mb-3 flex items-start gap-2">
        <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-canvas text-xs font-semibold text-slate">
          {step}
        </span>
        <div>
          <h4 className="text-sm font-semibold text-ink">{title}</h4>
          {description && <p className="text-xs text-slate">{description}</p>}
        </div>
      </div>
      <div className="flex flex-col gap-2">{children}</div>
    </section>
  );
}

function MoneyAdornment({ currency }: { currency: Currency }) {
  return <InputAdornment position="start">{currencySymbol(currency)}</InputAdornment>;
}

export default function BudgetForm({ open, onClose, orderId, existingBudget, paymentCurrency }: Props) {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const [selectedCurrency, setCurrency] = useState<Currency>(
    existingBudget?.currency ?? user?.currency ?? 'ARS',
  );
  const currency = paymentCurrency ?? selectedCurrency;
  const [printerId, setPrinterId] = useState(existingBudget?.printer_id ?? '');
  const [items, setItems] = useState<FilamentItem[]>(
    existingBudget?.filament_items?.map((i) => ({
      product_id: i.product_id,
      product_name: i.product_name,
      grams: i.grams,
    })) ?? [{ product_id: null, product_name: null, grams: 100 }],
  );
  const [useManualFilament, setUseManualFilament] = useState(
    existingBudget?.manual_filament_cost != null,
  );
  const [manualFilamentCost, setManualFilamentCost] = useState(
    existingBudget?.manual_filament_cost?.toString() ?? '',
  );
  const [manualGrams, setManualGrams] = useState(
    existingBudget?.manual_grams?.toString() ?? '',
  );
  const [hours, setHours] = useState(existingBudget?.hours?.toString() ?? '0');
  const [minutes, setMinutes] = useState(existingBudget?.minutes?.toString() ?? '0');
  const [extraCosts, setExtraCosts] = useState(existingBudget?.extra_costs?.toString() ?? '0');
  const [assemblyCost, setAssemblyCost] = useState(existingBudget?.assembly_cost?.toString() ?? '0');
  const [sandingCost, setSandingCost] = useState(existingBudget?.sanding_cost?.toString() ?? '0');
  const [paintingCost, setPaintingCost] = useState(existingBudget?.painting_cost?.toString() ?? '0');
  const [postProcessingEnabled, setPostProcessingEnabled] = useState(
    Boolean((existingBudget?.assembly_cost ?? 0) || (existingBudget?.sanding_cost ?? 0) || (existingBudget?.painting_cost ?? 0)),
  );
  const [marginMultiplier, setMarginMultiplier] = useState(existingBudget?.margin_multiplier?.toString() ?? '4');
  const [manualPrice, setManualPrice] = useState(
    existingBudget?.manual_price?.toString() ?? '',
  );
  const [notes, setNotes] = useState(existingBudget?.notes ?? '');

  const [preview, setPreview] = useState<BudgetResponse | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [marginError, setMarginError] = useState<string | null>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const { data: filaments } = useQuery<Filament[]>({
    queryKey: ['filaments'],
    queryFn: () => fetchFilaments(),
  });

  const { data: printers } = useQuery<Printer[]>({
    queryKey: ['printers'],
    queryFn: () => fetchPrinters(),
  });

  const buildPayload = useCallback((): {
    currency: Currency;
    printer_id: string | null;
    filament_items: FilamentItemInput[];
    manual_filament_cost: number | null;
    manual_grams: number | null;
    hours: number;
    minutes: number;
    margin_type: BudgetMarginType;
    margin_multiplier: number | null;
    extra_costs: number;
    assembly_cost: number;
    sanding_cost: number;
    painting_cost: number;
    manual_price: number | null;
    notes: string;
  } => {
    const filamentItems: FilamentItemInput[] = useManualFilament
      ? []
      : items.map((i) => ({
          product_id: i.product_id || null,
          product_name: i.product_id ? null : (i.product_name || null),
          grams: i.grams,
        }));
    const parsedMargin = parseFloat(marginMultiplier);
    const effectiveMargin = Number.isFinite(parsedMargin) && parsedMargin > 0 ? parsedMargin : 0;
    return {
      currency,
      printer_id: printerId || null,
      filament_items: filamentItems,
      manual_filament_cost: useManualFilament ? (parseFloat(manualFilamentCost) || null) : null,
      manual_grams: useManualFilament ? (parseFloat(manualGrams) || null) : null,
      hours: parseInt(hours) || 0,
      minutes: Math.min(parseInt(minutes) || 0, 59),
      margin_type: marginTypeFor(effectiveMargin),
      margin_multiplier: effectiveMargin || null,
      extra_costs: parseFloat(extraCosts) || 0,
      assembly_cost: postProcessingEnabled ? (parseFloat(assemblyCost) || 0) : 0,
      sanding_cost: postProcessingEnabled ? (parseFloat(sandingCost) || 0) : 0,
      painting_cost: postProcessingEnabled ? (parseFloat(paintingCost) || 0) : 0,
      manual_price: manualPrice ? (parseFloat(manualPrice) || null) : null,
      notes: notes || '',
    };
  }, [currency, printerId, items, useManualFilament, manualFilamentCost, manualGrams, hours, minutes, marginMultiplier, extraCosts, postProcessingEnabled, assemblyCost, sandingCost, paintingCost, manualPrice, notes]);

  useEffect(() => {
    if (!open) return;
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(async () => {
      try {
        setPreviewError(null);
        const payload = buildPayload();
        const result = await previewBudget(orderId, payload);
        setPreview(result);
      } catch (err) {
        setPreview(null);
        setPreviewError(normalizeApiError(err, 'Error en previsualización'));
      }
    }, 500);
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [open, orderId, buildPayload]);

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload = buildPayload();
      if (existingBudget) {
        return updateBudget(orderId, payload);
      }
      return createBudget(orderId, payload);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['budget', orderId] });
      queryClient.invalidateQueries({ queryKey: ['order', orderId] });
      queryClient.invalidateQueries({ queryKey: ['orders'] });
      onClose();
    },
    onError: (err: unknown) => setPreviewError(normalizeApiError(err, 'No se pudo guardar el presupuesto')),
  });

  const submitBudget = () => {
    const parsed = Number(marginMultiplier);
    if (!marginMultiplier.trim() || !Number.isFinite(parsed) || parsed <= 0) {
      const message = normalizeBudgetMarginError({ detail: [{ loc: ['body', 'margin_multiplier'], msg: 'invalid' }] });
      setMarginError(message);
      setPreviewError(message);
      return;
    }
    setMarginError(null);
    saveMutation.mutate();
  };

  const addItem = () => {
    setItems((prev) => [...prev, { product_id: null, product_name: null, grams: 100 }]);
  };

  const removeItem = (index: number) => {
    setItems((prev) => prev.filter((_, i) => i !== index));
  };

  const updateItem = (index: number, field: keyof FilamentItem, value: string | null | number) => {
    setItems((prev) => {
      const next = [...prev];
      (next[index] as any)[field] = value;
      return next;
    });
  };

  const handleFilamentSelect = (index: number, filamentId: string) => {
    const filament = filaments?.find((f) => f.id === filamentId);
    updateItem(index, 'product_id', filamentId);
    updateItem(index, 'product_name', filament?.color_name ?? null);
  };

  const parsedMargin = parseFloat(marginMultiplier);
  const selectedMarginOption = BUDGET_MARGIN_OPTIONS.find((option) => option.multiplier === parsedMargin);
  const handlePostProcessingToggle = (enabled: boolean) => {
    setPostProcessingEnabled(enabled);
    if (!enabled) {
      setAssemblyCost('0');
      setSandingCost('0');
      setPaintingCost('0');
    }
  };

  return (
    <RightDrawer
      open={open}
      onClose={onClose}
      width={600}
      title={existingBudget ? 'Editar presupuesto' : 'Generar presupuesto'}
      subtitle="El precio se recalcula automáticamente mientras editás."
      summary={
        <div className="flex items-end justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-wide text-slate">Precio final</p>
            {preview ? (
              <p className="text-[1.35rem] font-semibold leading-tight text-ink">
                {currencySymbol(preview.currency)}{preview.final_price.toFixed(2)}
              </p>
            ) : (
              <p className="text-sm text-slate">
                {previewError ? 'Sin calcular' : 'Calculando...'}
              </p>
            )}
          </div>
          {preview && (
            <div className="text-right text-xs text-slate">
              <p>Subtotal + margen: {currencySymbol(preview.currency)}{preview.total_before_margin.toFixed(2)}</p>
              <p>Margen ×{preview.margin_multiplier}</p>
              {preview.manual_price != null && <p>Precio manual activo</p>}
            </div>
          )}
        </div>
      }
      footer={
        <>
          <Button onClick={onClose} disabled={saveMutation.isPending}>Cancelar</Button>
          <Button
            variant="contained"
            onClick={submitBudget}
            disabled={saveMutation.isPending}
            startIcon={saveMutation.isPending ? <CircularProgress size={18} /> : undefined}
          >
            {saveMutation.isPending ? 'Guardando...' : 'Guardar'}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <BudgetSection
          step={1}
          title="Producción"
          description="Equipo y tiempo que definen energía y amortización."
        >
          <div className="flex flex-wrap items-end gap-2">
            <FormControl size="small" sx={{ width: 150 }}>
              <InputLabel id="budget-currency-label">Moneda</InputLabel>
              <Select<string>
                value={currency}
                label="Moneda"
                labelId="budget-currency-label"
                disabled={!!paymentCurrency}
                onChange={(e) => setCurrency(e.target.value as Currency)}
              >
                {CURRENCY_OPTIONS.map((c) => (
                  <MenuItem key={c.value} value={c.value}>
                    {c.label}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
            <FormControl size="small" sx={{ flex: 1, minWidth: 220 }}>
              <InputLabel>Impresora</InputLabel>
              <Select<string>
                value={printerId}
                label="Impresora"
                onChange={(e) => setPrinterId(e.target.value)}
              >
                <MenuItem value="">Sin impresora (valores por defecto)</MenuItem>
                {printers?.map((p) => (
                  <MenuItem key={p.id} value={p.id}>
                    {p.name}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <TextField
              label="Horas"
              type="number"
              value={hours}
              onChange={(e) => setHours(e.target.value)}
              size="small"
              sx={{ width: 110 }}
              slotProps={{ htmlInput: { min: 0 } }}
            />
            <TextField
              label="Minutos"
              type="number"
              value={minutes}
              onChange={(e) => setMinutes(e.target.value)}
              size="small"
              sx={{ width: 110 }}
              slotProps={{ htmlInput: { min: 0, max: 59 } }}
            />
          </div>
        </BudgetSection>

        <BudgetSection
          step={2}
          title="Materiales"
          description={useManualFilament
            ? 'Cargá un costo total de filamento cuando todavía no sabés qué materiales vas a usar.'
            : 'Elegí los filamentos y los gramos que necesita la pieza.'}
        >
          <FormControlLabel
            control={
              <Switch
                checked={useManualFilament}
                onChange={(e) => setUseManualFilament(e.target.checked)}
              />
            }
            label="Usar costo manual de filamento"
          />

          {useManualFilament ? (
            <div className="flex flex-wrap items-center gap-2">
              <TextField
                label="Costo manual de filamento"
                type="number"
                value={manualFilamentCost}
                onChange={(e) => setManualFilamentCost(e.target.value)}
                size="small"
                sx={{ width: 240 }}
                slotProps={{
                  input: { startAdornment: <MoneyAdornment currency={currency} /> },
                  htmlInput: { min: 0, step: 0.01 },
                }}
              />
              <TextField
                label="Gramos"
                type="number"
                value={manualGrams}
                onChange={(e) => setManualGrams(e.target.value)}
                size="small"
                sx={{ width: 110 }}
                slotProps={{ htmlInput: { min: 1 } }}
              />
            </div>
          ) : (
            <div className="flex flex-col gap-2">
              {items.map((item, idx) => (
                <div key={itemKey(idx)} className="rounded-md border border-line bg-canvas p-2">
                  <div className="mb-1 flex items-center justify-between">
                    <span className="text-xs font-medium text-slate">Filamento {idx + 1}</span>
                    <IconButton
                      size="small"
                      color="error"
                      aria-label={`Quitar filamento ${idx + 1}`}
                      onClick={() => removeItem(idx)}
                      disabled={items.length <= 1}
                    >
                      <DeleteIcon fontSize="small" />
                    </IconButton>
                  </div>
                  <Box
                    sx={{
                      display: 'grid',
                      gridTemplateColumns: { xs: 'minmax(0, 1fr)', sm: 'minmax(0, 1fr) 110px' },
                      gap: 2,
                    }}
                  >
                    <FormControl size="small" fullWidth>
                      <InputLabel>Producto</InputLabel>
                      <Select<string>
                        value={item.product_id ?? ''}
                        label="Producto"
                        onChange={(e) => handleFilamentSelect(idx, e.target.value)}
                      >
                        {filaments?.map((f) => (
                          <MenuItem key={f.id} value={f.id}>
                            {f.color_name} — {f.filament_type} ({currencySymbol(currency)}{f.price_per_kg}/kg)
                          </MenuItem>
                        ))}
                      </Select>
                    </FormControl>
                    <TextField
                      label="Gramos"
                      type="number"
                      size="small"
                      value={item.grams || ''}
                      onChange={(e) => updateItem(idx, 'grams', parseFloat(e.target.value) || 0)}
                      fullWidth
                      slotProps={{ htmlInput: { min: 1 } }}
                    />
                  </Box>
                </div>
              ))}
              <Button startIcon={<AddIcon />} size="small" onClick={addItem} sx={{ alignSelf: 'flex-start' }}>
                Agregar filamento
              </Button>
            </div>
          )}
        </BudgetSection>

        <BudgetSection
          step={3}
          title="Costos adicionales"
          description="Sumá gastos que no dependen del filamento ni del tiempo de impresión."
        >
          <TextField
            label="Costos extra"
            type="number"
            value={extraCosts}
            onChange={(e) => setExtraCosts(e.target.value)}
            size="small"
            sx={{ width: 240 }}
            helperText="Pintura, consumibles, embalaje u otros gastos."
            slotProps={{
              input: { startAdornment: <MoneyAdornment currency={currency} /> },
              htmlInput: { min: 0, step: 0.01 },
            }}
          />
          <div className="rounded-md border border-line bg-canvas p-2">
            <FormControlLabel
              control={
                <Switch
                  checked={postProcessingEnabled}
                  onChange={(e) => handlePostProcessingToggle(e.target.checked)}
                />
              }
              label="Requiere post-procesado"
            />
            {postProcessingEnabled && (
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <TextField
                  label="Ensamble"
                  type="number"
                  value={assemblyCost}
                  onChange={(e) => setAssemblyCost(e.target.value)}
                  size="small"
                  sx={{ width: 150 }}
                  slotProps={{
                    input: { startAdornment: <MoneyAdornment currency={currency} /> },
                    htmlInput: { min: 0, step: 0.01 },
                  }}
                />
                <TextField
                  label="Lijado"
                  type="number"
                  value={sandingCost}
                  onChange={(e) => setSandingCost(e.target.value)}
                  size="small"
                  sx={{ width: 150 }}
                  slotProps={{
                    input: { startAdornment: <MoneyAdornment currency={currency} /> },
                    htmlInput: { min: 0, step: 0.01 },
                  }}
                />
                <TextField
                  label="Pintura / barniz"
                  type="number"
                  value={paintingCost}
                  onChange={(e) => setPaintingCost(e.target.value)}
                  size="small"
                  sx={{ width: 170 }}
                  slotProps={{
                    input: { startAdornment: <MoneyAdornment currency={currency} /> },
                    htmlInput: { min: 0, step: 0.01 },
                  }}
                />
              </div>
            )}
          </div>
        </BudgetSection>

        <BudgetSection
          step={4}
          title="Precio de venta"
          description="El margen se aplica sobre el costo total. También podés fijar un precio manual."
        >
          <div>
            <p className="mb-1 text-xs font-medium text-slate">Margen de ganancia</p>
            <div className="grid grid-cols-2 gap-1">
              {BUDGET_MARGIN_OPTIONS.map((option) => (
                <Button
                  key={option.value}
                  aria-label={option.label}
                  size="small"
                  variant={parsedMargin === option.multiplier ? 'contained' : 'outlined'}
                  onClick={() => setMarginMultiplier(String(option.multiplier))}
                  sx={{ justifyContent: 'flex-start', px: 1.25, py: 0.75, textAlign: 'left' }}
                >
                  <span className="flex flex-col items-start leading-tight">
                    <span className="text-sm font-semibold">{option.label}</span>
                    <span className="text-[0.65rem] font-normal opacity-70">{option.reference}</span>
                  </span>
                </Button>
              ))}
            </div>
          </div>
          <TextField
            label="Multiplicador"
            type="number"
            value={marginMultiplier}
            onChange={(e) => { setMarginMultiplier(e.target.value); setMarginError(null); }}
            size="small"
            sx={{ width: 280 }}
            slotProps={{ htmlInput: { min: 0.01, max: 100, step: 0.1 } }}
            error={!!marginError}
            helperText={marginError ?? 'Los botones son referencias; otros valores válidos se usan como personalizado.'}
          />
          <p className="text-xs text-slate">
            Referencia: {selectedMarginOption ? `${selectedMarginOption.reference} (${selectedMarginOption.label})` : 'Personalizado'}
          </p>
          <TextField
            label="Precio manual (opcional)"
            type="number"
            value={manualPrice}
            onChange={(e) => setManualPrice(e.target.value)}
            size="small"
            sx={{ width: 240 }}
            helperText="Si se define, reemplaza el precio calculado."
            slotProps={{
              input: { startAdornment: <MoneyAdornment currency={currency} /> },
              htmlInput: { min: 0, step: 0.01 },
            }}
          />
        </BudgetSection>

        <BudgetSection
          step={5}
          title="Notas"
          description="Opcional. Podés dejar detalles del presupuesto."
        >
          <TextField
            label="Notas"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            multiline
            rows={3}
            size="small"
            fullWidth
          />
        </BudgetSection>

        <div className="rounded-md border border-line bg-canvas p-3">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-semibold">Previsualización</p>
            {preview && (
              <p className="text-xs text-slate">
                {preview.printer_name ? `Impresora: ${preview.printer_name}` : 'Parámetros por defecto'}
              </p>
            )}
          </div>
          {preview ? (
            <>
              <p className="mb-2 text-xs text-slate">
                {preview.power_watts?.toFixed(0) ?? '120'}W · {preview.lifespan_hours?.toFixed(0) ?? MACHINE_DEFAULT_FALLBACKS[preview.currency].lifespan_hours}h de vida útil · repuestos {currencySymbol(preview.currency)}{preview.spare_parts_cost?.toFixed(2) ?? '150000.00'}
              </p>
              <Table size="small">
                <TableBody>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 600 }}>Filamento total</TableCell>
                    <TableCell align="right">{currencySymbol(preview.currency)}{preview.filament_total.toFixed(2)}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 600 }}>Electricidad</TableCell>
                    <TableCell align="right">{currencySymbol(preview.currency)}{preview.electricity_cost.toFixed(2)}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 600 }}>Amortización</TableCell>
                    <TableCell align="right">{currencySymbol(preview.currency)}{preview.amortization_cost.toFixed(2)}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 600 }}>Margen de error ({preview.error_margin_percent}%)</TableCell>
                    <TableCell align="right">
                      {currencySymbol(preview.currency)}
                      {(preview.subtotal_with_error - preview.subtotal).toFixed(2)}
                    </TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 600 }}>Costos extra</TableCell>
                    <TableCell align="right">{currencySymbol(preview.currency)}{preview.extra_costs.toFixed(2)}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 600 }}>Post-procesado</TableCell>
                    <TableCell align="right">{currencySymbol(preview.currency)}{preview.post_processing_total.toFixed(2)}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 600 }}>Subtotal + margen ({preview.margin_multiplier}x)</TableCell>
                    <TableCell align="right">{currencySymbol(preview.currency)}{preview.total_before_margin.toFixed(2)}</TableCell>
                  </TableRow>
                  {preview.manual_price != null && (
                    <TableRow>
                      <TableCell sx={{ fontWeight: 600 }}>Precio manual</TableCell>
                      <TableCell align="right">{currencySymbol(preview.currency)}{preview.manual_price.toFixed(2)}</TableCell>
                    </TableRow>
                  )}
                  <TableRow>
                    <TableCell sx={{ fontWeight: 700, fontSize: '1.1rem' }}>Precio final pieza</TableCell>
                    <TableCell align="right" sx={{ fontWeight: 700, fontSize: '1.1rem' }}>
                      {currencySymbol(preview.currency)}{preview.final_price.toFixed(2)}
                    </TableCell>
                  </TableRow>
                </TableBody>
              </Table>
            </>
          ) : (
            <p className="text-sm text-slate">
              Completá los datos para ver el cálculo automático.
            </p>
          )}
          {previewError && (
            <Alert severity="info" sx={{ fontSize: '0.85rem', mt: 1 }}>
              {previewError}
            </Alert>
          )}
          {saveMutation.isError && (
            <Alert severity="error" sx={{ mt: 1 }}>
              {saveMutation.error instanceof Error ? saveMutation.error.message : 'Error al guardar'}
            </Alert>
          )}
        </div>
      </div>
    </RightDrawer>
  );
}
