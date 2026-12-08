'use client';

import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import {
  Button, Chip, CircularProgress, Alert, Table, TableBody, TableCell, TableRow, TextField,
  Dialog, DialogActions, DialogContent, DialogTitle, FormControl, InputLabel, MenuItem, Select,
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import AddIcon from '@mui/icons-material/Add';
import EditIcon from '@mui/icons-material/Edit';
import LocalShippingIcon from '@mui/icons-material/LocalShipping';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import ProtectedRoute from '@/app/protected-route';
import {
  ApiResponseError, referralLabel, fetchOrderDetail, updateOrderStatus,
  fetchBudget, fetchPrinters, fetchOrderStatusHistory,
  updateQuoteNotes, updatePaymentAgreement, downloadBudgetPdf,
  type OrderDetail, type BudgetResponse, type Printer, type OrderStatusHistoryEntry,
} from '@/app/api';
import { normalizeApiError } from '@/app/error-normalizer';
import BudgetForm from '@/components/BudgetForm';
import BudgetBreakdown from '@/components/BudgetBreakdown';
import DeliveryCostDialog from '@/components/DeliveryCostDialog';
import OrderAttachments from '@/components/OrderAttachments';
import OrderPaymentForm, { useOrderPayment } from '@/components/OrderPaymentForm';
import { statusColor, statusChipSx, statusLabel, workTypeLabel, getStatusActions, OrderStatuses } from '@/utils/order';

export default function OrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [budgetFormOpen, setBudgetFormOpen] = useState(false);
  const [deliveryCostOpen, setDeliveryCostOpen] = useState(false);
  const [printerDialogOpen, setPrinterDialogOpen] = useState(false);
  const [selectedPrinterId, setSelectedPrinterId] = useState('');
  const [quoteNotes, setQuoteNotes] = useState('');
  const [paymentAgreement, setPaymentAgreement] = useState('');
  const [exportError, setExportError] = useState('');

  const { data: order, isLoading, error } = useQuery<OrderDetail>({
    queryKey: ['order', id],
    queryFn: () => fetchOrderDetail(id),
    enabled: !!id,
  });

  useEffect(() => {
    setQuoteNotes(order?.quote_notes ?? '');
    setPaymentAgreement(order?.payment_agreement ?? '');
  }, [order?.id, order?.quote_notes, order?.payment_agreement]);

  const quoteNotesMutation = useMutation({
    mutationFn: (value: string) => updateQuoteNotes(id, value),
    onSuccess: (updated) => queryClient.setQueryData(['order', id], updated),
  });
  const paymentAgreementMutation = useMutation({
    mutationFn: (value: string) => updatePaymentAgreement(id, value),
    onSuccess: (updated) => queryClient.setQueryData(['order', id], updated),
  });
  const exportMutation = useMutation({
    mutationFn: () => downloadBudgetPdf(id),
    onMutate: () => setExportError(''),
    onSuccess: ({ blob, filename }) => {
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    },
    onError: (err) => setExportError(err instanceof Error ? err.message : 'No se pudo exportar el presupuesto'),
  });

  const { data: history = [], isLoading: historyLoading } = useQuery<OrderStatusHistoryEntry[]>({
    queryKey: ['order-history', id],
    queryFn: () => fetchOrderStatusHistory(id),
    enabled: !!id,
  });

  const {
    data: budget,
    isLoading: budgetLoading,
  } = useQuery<BudgetResponse>({
    queryKey: ['budget', id],
    queryFn: () => fetchBudget(id),
    enabled: !!id,
    retry: false,
  });

  const { data: printers = [], isLoading: printersLoading } = useQuery<Printer[]>({
    queryKey: ['printers'],
    queryFn: fetchPrinters,
    enabled: printerDialogOpen,
  });

  const statusMutation = useMutation({
    mutationFn: ({ newStatus, printerId }: { newStatus: string; printerId?: string }) => (
      updateOrderStatus(id, newStatus, undefined, undefined, printerId)
    ),
    onSuccess: async (_data, variables) => {
      const refreshedOrder = queryClient.invalidateQueries({ queryKey: ['order', id] });
      queryClient.invalidateQueries({ queryKey: ['orders'] });
      const refreshedHistory = queryClient.invalidateQueries({ queryKey: ['order-history', id] });
      queryClient.invalidateQueries({ queryKey: ['printer-queue'] });
      queryClient.invalidateQueries({ queryKey: ['printer-queue', 'eligible-orders'] });
      setPrinterDialogOpen(false);
      setSelectedPrinterId('');
      if (variables.newStatus === OrderStatuses.QUOTING) {
        setBudgetFormOpen(true);
      }
      if (variables.newStatus === OrderStatuses.CLOSED) {
        queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
        queryClient.invalidateQueries({ queryKey: ['reports-overview'] });
        await Promise.all([refreshedOrder, refreshedHistory]);
      }
    },
    onError: async (error, variables) => {
      if (variables.newStatus === OrderStatuses.CLOSED
          && error instanceof ApiResponseError && error.status === 409) {
        await queryClient.invalidateQueries({ queryKey: ['order', id] });
      }
    },
  });

  const payment = useOrderPayment(order, { disabled: statusMutation.isPending });

  const isProduct = order?.order_category === 'product';

  if (isLoading) {
    return (
      <ProtectedRoute>
        <div className="mx-auto w-full max-w-4xl px-3 py-4">
          <div className="flex justify-center p-4"><CircularProgress /></div>
        </div>
      </ProtectedRoute>
    );
  }

  if (!order) {
    return (
      <ProtectedRoute>
        <div className="mx-auto w-full max-w-4xl px-3 py-4">
          <Alert severity="error">{error instanceof Error ? error.message : 'Order not found'}</Alert>
          <Button startIcon={<ArrowBackIcon />} onClick={() => router.push('/dashboard')} sx={{ mt: 2 }}>Volver al dashboard</Button>
        </div>
      </ProtectedRoute>
    );
  }

  const actions = getStatusActions(order.work_type)[order.status] || [];
  const modelLinks = order.model_links ?? (order.model_link ? [order.model_link] : []);
  const isMutationPending = statusMutation.isPending;
  const printingBlockedByMissingBudget = !isProduct && order.status === OrderStatuses.QUOTING && (budgetLoading || !budget);
  const closureError = statusMutation.isError && statusMutation.variables?.newStatus === OrderStatuses.CLOSED;
  let closureMessage: string | undefined;
  if (isMutationPending) closureMessage = 'Actualizando el estado del pedido…';
  else if (payment.isSaving) closureMessage = 'Guardando el importe pagado…';
  else if (order.total_amount === null) closureMessage = 'El pedido necesita un total final para poder cerrarse.';
  else if (payment.isDirty) closureMessage = 'Guardá el importe pagado antes de cerrar el pedido.';
  else if (!order.is_paid_in_full) closureMessage = 'El importe pagado debe cubrir el total final.';

  const handleStatusAction = (targetStatus: string) => {
    if (targetStatus === OrderStatuses.PRINTING) {
      setPrinterDialogOpen(true);
      return;
    }
    statusMutation.mutate({ newStatus: targetStatus });
  };

  const startPrinting = () => {
    if (!selectedPrinterId) return;
    statusMutation.mutate({ newStatus: OrderStatuses.PRINTING, printerId: selectedPrinterId });
  };

  const hasActions = actions.length > 0;

  return (
    <ProtectedRoute>
      {/* Page content — bottom padding leaves room for the sticky footer */}
      <div className={`mx-auto w-full py-4 sm:px-3 ${isProduct ? 'max-w-4xl' : 'max-w-[1440px]'} ${hasActions ? 'pb-24' : ''}`}>
        <Button startIcon={<ArrowBackIcon />} onClick={() => router.push('/dashboard')} sx={{ mb: 2 }}>
          Volver al dashboard
        </Button>

        <div className={`grid grid-cols-1 items-start gap-3 ${isProduct ? '' : 'xl:grid-cols-2'}`}>
          <section aria-label="Detalles del pedido" className="flex min-w-0 flex-col gap-3">
            {/* ── Pedido tab ─────────────────────────────────────────────────── */}
            <div className="card rounded-md border border-line bg-snow p-2 sm:p-4">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-1">
                <h2 className="text-[1.5rem] font-semibold">Pedido</h2>
                {order.order_category === 'product' && order.status === OrderStatuses.NEW && (
                  <Button size="small" variant="outlined" onClick={() => exportMutation.mutate()} disabled={exportMutation.isPending}>
                    Exportar PDF
                  </Button>
                )}
                <Chip label={statusLabel(order.status)} color={statusColor(order.status) as any} size="medium" />
              </div>

              {order.production_inputs_removed_at && (
                <Alert severity="info" className="mb-3">
                  Los archivos y datos técnicos de producción se eliminaron después de cinco meses.
                  Los datos del pedido, pagos y presupuestos siguen disponibles.
                </Alert>
              )}

              <Table size="small" className="table-fixed [overflow-wrap:anywhere] [&_td]:px-1 sm:[&_td]:px-2">
                <TableBody>
                  <TableRow>
                    <TableCell className="w-[38%] font-semibold sm:w-[180px]">ID</TableCell>
                    <TableCell className="font-mono">{order.id}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell className="font-semibold">Cliente</TableCell>
                    <TableCell>{order.customer_name}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell className="font-semibold">Email</TableCell>
                    <TableCell>{order.customer_email}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell className="font-semibold">Tipo de Trabajo</TableCell>
                    <TableCell>{workTypeLabel(order.work_type)}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell className="font-semibold">Categoría</TableCell>
                    <TableCell>{order.order_category === 'print' ? 'Impresión' : 'Producto'}</TableCell>
                  </TableRow>
                  {order.order_category === 'print' && (
                    <TableRow>
                      <TableCell className="font-semibold">Servicios</TableCell>
                      <TableCell>
                        {order.needs_3d_printing ? '3d printing, ' : ''}
                        {order.needs_3d_modelling ? '3d modelling, ' : ''}
                      </TableCell>
                    </TableRow>
                  )}
                  {order.dimensions && (
                    <TableRow>
                      <TableCell className="font-semibold">Dimensiones</TableCell>
                      <TableCell className="font-mono">{order.dimensions}</TableCell>
                    </TableRow>
                  )}
                  {modelLinks.length > 0 && (
                    <TableRow>
                      <TableCell className="font-semibold">{modelLinks.length === 1 ? 'Enlace al modelo' : 'Enlaces al modelo'}</TableCell>
                      <TableCell>
                        <ul className="flex flex-col gap-0.5">
                          {modelLinks.map((link, index) => (
                            <li key={`${link}-${index}`}>
                              <a href={link} target="_blank" rel="noopener noreferrer" className="text-primary underline">
                                {modelLinks.length === 1 ? 'Abrir modelo' : `Abrir modelo ${index + 1}`}
                              </a>
                            </li>
                          ))}
                        </ul>
                      </TableCell>
                    </TableRow>
                  )}
                  {order.needed_by_date && <TableRow><TableCell className="font-semibold">¿Cuándo lo necesitás?</TableCell>
                    <TableCell>{order.needed_by_date}</TableCell></TableRow>}
                  <TableRow><TableCell className="font-semibold">¿Dónde nos conociste?</TableCell>
                    <TableCell>{referralLabel(order.referral_source)}</TableCell></TableRow>
                  <TableRow>
                    <TableCell className="font-semibold">Entrega</TableCell>
                    <TableCell>{order.type_of_delivery}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell className="font-semibold">Descripción</TableCell>
                    <TableCell className="whitespace-pre-wrap">{order.description}</TableCell>
                  </TableRow>
                  <TableRow>
                    <TableCell className="font-semibold">Fecha de Creación</TableCell>
                    <TableCell>{new Date(order.created_at).toLocaleDateString()}</TableCell>
                  </TableRow>
                </TableBody>
              </Table>
              {order.files && order.files.length > 0 && <OrderAttachments orderId={order.id} files={order.files} />}
              <section className="mt-3 border-t border-line pt-3">
                <OrderPaymentForm order={order} payment={payment} inputId="order-payment-amount" />
                {order.production_inputs_removed_at ? (
                  <dl className="mt-4 grid gap-3">
                    {order.order_category === 'print' && (
                      <div>
                        <dt className="font-semibold">Notas adicionales</dt>
                        <dd className="m-0 whitespace-pre-wrap [overflow-wrap:anywhere]">{order.quote_notes || 'Sin notas adicionales'}</dd>
                      </div>
                    )}
                    <div>
                      <dt className="font-semibold">Condiciones de pago</dt>
                      <dd className="m-0 whitespace-pre-wrap [overflow-wrap:anywhere]">{order.payment_agreement || 'Sin condiciones de pago'}</dd>
                    </div>
                  </dl>
                ) : <div className="mt-4 grid gap-3">
                  {order.order_category === 'print' && <div>
                    <TextField fullWidth multiline minRows={2} maxRows={6} label="Notas adicionales"
                      value={quoteNotes} onChange={(event) => setQuoteNotes(event.target.value)} inputProps={{ maxLength: 2000 }} />
                    <div className="mt-1 flex items-center gap-2">
                      <Button size="small" variant="outlined" disabled={quoteNotesMutation.isPending}
                        onClick={() => quoteNotesMutation.mutate(quoteNotes)}>Guardar notas</Button>
                      <Button size="small" disabled={quoteNotesMutation.isPending}
                        onClick={() => { setQuoteNotes(''); quoteNotesMutation.mutate(''); }}>Limpiar</Button>
                      {quoteNotesMutation.isError && <Alert severity="error">{quoteNotesMutation.error.message}</Alert>}
                    </div>
                  </div>}
                  <div>
                    <TextField fullWidth multiline minRows={2} maxRows={6} label="Condiciones de pago"
                      value={paymentAgreement} onChange={(event) => setPaymentAgreement(event.target.value)} inputProps={{ maxLength: 1000 }} />
                    <div className="mt-1 flex items-center gap-2">
                      <Button size="small" variant="outlined" disabled={paymentAgreementMutation.isPending}
                        onClick={() => paymentAgreementMutation.mutate(paymentAgreement)}>Guardar condiciones</Button>
                      <Button size="small" disabled={paymentAgreementMutation.isPending}
                        onClick={() => { setPaymentAgreement(''); paymentAgreementMutation.mutate(''); }}>Limpiar</Button>
                      {paymentAgreementMutation.isError && <Alert severity="error">{paymentAgreementMutation.error.message}</Alert>}
                    </div>
                  </div>
                </div>}
                {exportError && <Alert severity="error" className="mt-2">{exportError}</Alert>}
                {closureError && (
                  <Alert severity="error" className="mt-2">
                    {normalizeApiError(statusMutation.error, 'No se pudo cerrar el pedido')}
                  </Alert>
                )}
              </section>
            </div>

            {/* ── Costo de Entrega ────────────────────────────────────────────── */}
            {order.type_of_delivery === 'Delivery' && (
              <div className="card rounded-md border border-line bg-snow p-2 sm:p-4">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-1">
                  <h3 className="text-[1.25rem] font-semibold">Costo de Entrega</h3>
                  <Button
                    variant="outlined"
                    size="small"
                    startIcon={<LocalShippingIcon />}
                    onClick={() => setDeliveryCostOpen(true)}
                  >
                    Agregar costo de Entrega
                  </Button>
                </div>
                {order.delivery_embalaje != null || order.delivery_precio_envio != null ? (
                  <div className="text-sm text-slate">
                    <p>Embalaje: ${order.delivery_embalaje ?? '—'}</p>
                    <p>Precio de envío: ${order.delivery_precio_envio ?? '—'}</p>
                  </div>
                ) : (
                  <p className="text-sm text-slate">Todavía no se cargó el costo de entrega.</p>
                )}
              </div>
            )}

            {/* ── Historial de Pedidos — horizontal timeline ──────────────────── */}
            {history.length > 0 && (
              <div className="card min-w-0 overflow-hidden rounded-md border border-line bg-snow p-2 sm:p-4">
                <h3 className="mb-4 text-[1.25rem] font-semibold">Historial de Pedidos</h3>

                {historyLoading ? (
                  <div className="flex justify-center p-4"><CircularProgress size={24} /></div>
                ) : (
                  /* Scrollable horizontal track */
                  <div className="overflow-x-auto pb-2">
                    <div
                      className="relative flex items-start gap-0"
                      style={{ minWidth: `${history.length * 160}px` }}
                    >
                      {/* Horizontal connector line running through the dots */}
                      <div
                        className="absolute top-[18px] left-0 right-0 h-[2px] bg-line"
                        aria-hidden="true"
                      />

                      {history.map((entry, index) => {
                        const isCurrent = index === history.length - 1;
                        const chipColor = statusColor(entry.to_status) as any;
                        return (
                          <div
                            key={entry.id}
                            className="relative flex flex-col items-center"
                            style={{ flex: '1 0 160px', minWidth: '160px' }}
                          >
                            {/* Dot on the line */}
                            <div
                              className={`relative z-10 flex h-9 w-9 items-center justify-center rounded-full border-2 border-line bg-snow transition-transform ${
                                isCurrent ? 'scale-110 border-primary/60 shadow-sm' : ''
                              }`}
                            >
                              <span
                                className={`h-3 w-3 rounded-full ${
                                  isCurrent ? 'bg-primary' : 'bg-slate/40'
                                }`}
                              />
                            </div>

                            {/* Label below dot */}
                            <div className="mt-2 w-full px-1 text-center">
                              <Chip
                                label={statusLabel(entry.to_status)}
                                color={chipColor}
                                size="small"
                                variant={isCurrent ? 'filled' : 'outlined'}
                                sx={{ maxWidth: '100%', fontSize: '0.68rem' }}
                              />
                              <p className="mt-1 text-[0.68rem] text-slate leading-tight">
                                {new Date(entry.created_at).toLocaleDateString('es-AR', {
                                  day: '2-digit',
                                  month: '2-digit',
                                  year: '2-digit',
                                })}
                              </p>
                              <p className="text-[0.68rem] text-slate leading-tight">
                                {new Date(entry.created_at).toLocaleTimeString('es-AR', {
                                  hour: '2-digit',
                                  minute: '2-digit',
                                })}
                              </p>
                              <p className="mt-0.5 text-[0.65rem] text-slate/70 truncate max-w-[140px] mx-auto">
                                {entry.changed_by_name}
                              </p>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            )}
          </section>

          {/* ── Presupuesto ─────────────────────────────────────────────────── */}
          {!isProduct && (
            <section aria-labelledby="order-budget-heading" className="card min-w-0 rounded-md border border-line bg-snow p-2 sm:p-4">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-1">
                <h3 id="order-budget-heading" className="text-[1.25rem] font-semibold">Presupuesto</h3>
                {order.order_category === 'print' && budget && order.status === OrderStatuses.QUOTING && (
                  <Button size="small" variant="outlined" onClick={() => exportMutation.mutate()} disabled={exportMutation.isPending}>
                    Exportar PDF
                  </Button>
                )}
                {budget && order.status === OrderStatuses.QUOTING && (
                  <Button
                    variant="outlined"
                    size="small"
                    startIcon={<EditIcon />}
                    onClick={() => setBudgetFormOpen(true)}
                  >
                    Editar presupuesto
                  </Button>
                )}
              </div>

              {budgetLoading ? (
                <div className="flex justify-center p-4">
                  <CircularProgress size={24} />
                </div>
              ) : budget ? (
                <div className="overflow-x-auto [overflow-wrap:anywhere] [&_th]:whitespace-nowrap [&_th:first-child]:min-w-[96px] [&_th]:px-1 [&_td]:px-1 [&_td:not(:first-child)]:whitespace-nowrap">
                  <BudgetBreakdown budget={budget} orderId={id} />
                </div>
              ) : order.status === OrderStatuses.QUOTING ? (
                <div className="flex flex-col items-start gap-1.5 py-1">
                  <p className="text-sm text-slate">
                    No hay presupuesto para este pedido.
                  </p>
                  <Button
                    variant="contained"
                    startIcon={<AddIcon />}
                    onClick={() => setBudgetFormOpen(true)}
                  >
                    Generar presupuesto
                  </Button>
                </div>
              ) : (
                <p className="py-1 text-sm text-slate">
                  No hay presupuesto para este pedido.
                </p>
              )}
              {exportError && <Alert severity="error" className="mt-2">{exportError}</Alert>}
            </section>
          )}
        </div>
      </div>

      {/* ── Acciones — sticky footer ─────────────────────────────────────── */}
      {/* md:left-[248px] offsets past the permanent sidebar (DRAWER_WIDTH = 248) */}
      {hasActions && (
        <div className="fixed bottom-0 left-0 right-0 md:left-[248px] z-30 border-t border-line bg-snow/90 backdrop-blur-sm px-4 py-3 flex flex-wrap items-center gap-3">
          <span className="text-sm font-medium text-slate mr-1">Acciones:</span>
          {actions.map((action) => {
            const disabled = isMutationPending || payment.isSaving
              || (action.targetStatus === OrderStatuses.PRINTING && printingBlockedByMissingBudget)
              || (action.targetStatus === OrderStatuses.CLOSED && !!closureMessage);
            return (
              <Button
                key={action.targetStatus}
                variant="contained"
                color={action.color}
                size="small"
                onClick={() => handleStatusAction(action.targetStatus)}
                disabled={disabled}
              >
                {action.label}
              </Button>
            );
          })}
          {printingBlockedByMissingBudget && (
            <span className="text-xs text-slate ml-1">Generá un presupuesto antes de iniciar la impresión.</span>
          )}
          {order.status === OrderStatuses.DELIVERED && closureMessage && (
            <span className="text-xs text-slate">{closureMessage}</span>
          )}
          {statusMutation.isError && !closureError && (
            <span className="text-xs text-red-600 ml-1">
              {statusMutation.error instanceof Error ? statusMutation.error.message : 'Error al actualizar el estado'}
            </span>
          )}
        </div>
      )}

      <BudgetForm
        open={budgetFormOpen}
        onClose={() => setBudgetFormOpen(false)}
        orderId={id}
        existingBudget={budget ?? null}
        paymentCurrency={order.paid_amount > 0 ? order.currency : undefined}
      />

      <DeliveryCostDialog
        open={deliveryCostOpen}
        orderId={id}
        initialEmbalaje={order.delivery_embalaje}
        initialPrecioEnvio={order.delivery_precio_envio}
        onClose={() => setDeliveryCostOpen(false)}
      />

      <Dialog open={printerDialogOpen} onClose={() => setPrinterDialogOpen(false)} fullWidth maxWidth="sm">
        <DialogTitle>Seleccionar impresora</DialogTitle>
        <DialogContent className="flex flex-col gap-2 pt-2">
          {printersLoading ? (
            <div className="flex justify-center p-3"><CircularProgress size={24} /></div>
          ) : printers.length === 0 ? (
            <Alert severity="info">
              No hay impresoras activas. Registrá una impresora antes de iniciar la impresión.
            </Alert>
          ) : (
            <FormControl fullWidth>
              <InputLabel id="printing-printer-label">Impresora</InputLabel>
              <Select
                labelId="printing-printer-label"
                label="Impresora"
                value={selectedPrinterId}
                onChange={(event) => setSelectedPrinterId(event.target.value)}
              >
                {printers.map((printer) => (
                  <MenuItem key={printer.id} value={printer.id}>{printer.name}</MenuItem>
                ))}
              </Select>
            </FormControl>
          )}
          {statusMutation.isError && (
            <Alert severity="error">
              {statusMutation.error instanceof Error ? statusMutation.error.message : 'Error al iniciar la impresión'}
            </Alert>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPrinterDialogOpen(false)}>Cancelar</Button>
          {printers.length === 0 ? (
            <Button variant="contained" onClick={() => router.push('/dashboard/printers')}>Ir a impresoras</Button>
          ) : (
            <Button variant="contained" onClick={startPrinting} disabled={!selectedPrinterId || statusMutation.isPending}>
              Iniciar impresión
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </ProtectedRoute>
  );
}
