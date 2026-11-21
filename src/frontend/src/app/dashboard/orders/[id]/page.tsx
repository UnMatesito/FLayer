'use client';

import { useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import {
  Button, Chip, CircularProgress, Alert, Table, TableBody, TableCell, TableRow,
  Dialog, DialogActions, DialogContent, DialogTitle, FormControl, InputLabel, MenuItem, Select,
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import AddIcon from '@mui/icons-material/Add';
import EditIcon from '@mui/icons-material/Edit';
import LocalShippingIcon from '@mui/icons-material/LocalShipping';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import ProtectedRoute from '@/app/protected-route';
import {
  fetchOrderDetail, updateOrderStatus, fetchBudget, fetchPrinters, fetchOrderStatusHistory,
  type OrderDetail, type BudgetResponse, type Printer, type OrderStatusHistoryEntry,
} from '@/app/api';
import BudgetForm from '@/components/BudgetForm';
import BudgetBreakdown from '@/components/BudgetBreakdown';
import DeliveryCostDialog from '@/components/DeliveryCostDialog';
import { statusColor, statusLabel, workTypeLabel, getStatusActions, OrderStatuses } from '@/utils/order';

export default function OrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [budgetFormOpen, setBudgetFormOpen] = useState(false);
  const [deliveryCostOpen, setDeliveryCostOpen] = useState(false);
  const [printerDialogOpen, setPrinterDialogOpen] = useState(false);
  const [selectedPrinterId, setSelectedPrinterId] = useState('');

  const { data: order, isLoading, error } = useQuery<OrderDetail>({
    queryKey: ['order', id],
    queryFn: () => fetchOrderDetail(id),
    enabled: !!id,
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
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: ['order', id] });
      queryClient.invalidateQueries({ queryKey: ['orders'] });
      queryClient.invalidateQueries({ queryKey: ['order-history', id] });
      queryClient.invalidateQueries({ queryKey: ['printer-queue'] });
      queryClient.invalidateQueries({ queryKey: ['printer-queue', 'eligible-orders'] });
      setPrinterDialogOpen(false);
      setSelectedPrinterId('');
      if (variables.newStatus === OrderStatuses.QUOTING) {
        setBudgetFormOpen(true);
      }
    },
  });

  const isProduct = order?.work_type === 'product';

  if (isLoading) {
    return (
      <ProtectedRoute>
        <div className="mx-auto w-full max-w-4xl px-3 py-4">
          <div className="flex justify-center p-4"><CircularProgress /></div>
        </div>
      </ProtectedRoute>
    );
  }

  if (error || !order) {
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
  const isMutationPending = statusMutation.isPending;
  const printingBlockedByMissingBudget = !isProduct && order.status === OrderStatuses.QUOTING && (budgetLoading || !budget);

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

  return (
    <ProtectedRoute>
      <div className="mx-auto w-full max-w-4xl px-3 py-4">
        <Button startIcon={<ArrowBackIcon />} onClick={() => router.push('/dashboard')} sx={{ mb: 2 }}>
          Volver al dashboard
        </Button>

        <div className="mb-3 card rounded-md border border-line bg-snow p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-[1.5rem] font-semibold">Pedido</h2>
            <Chip label={statusLabel(order.status)} color={statusColor(order.status) as any} size="medium" />
          </div>

          <Table size="small">
            <TableBody>
              <TableRow>
                <TableCell className="w-[180px] font-semibold">ID</TableCell>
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
              <TableRow>
                <TableCell className="font-semibold">Entrega</TableCell>
                <TableCell>{order.type_of_delivery}</TableCell>
              </TableRow>
              <TableRow>
                <TableCell className="font-semibold">Descripción</TableCell>
                <TableCell className="whitespace-pre-wrap">{order.description}</TableCell>
              </TableRow>
              {!isProduct && (
                <TableRow>
                  <TableCell className="font-semibold">Filamento</TableCell>
                  <TableCell>
                    {order.filament_id ? (
                      <Chip label={`Filamento asignado (${order.grams_estimated ?? '?'}g estimados)`} size="small" color="info" variant="outlined" />
                    ) : (
                      <p className="text-sm text-slate">No asignado</p>
                    )}
                  </TableCell>
                </TableRow>
              )}
              <TableRow>
                <TableCell className="font-semibold">Fecha de Creación</TableCell>
                <TableCell>{new Date(order.created_at).toLocaleDateString()}</TableCell>
              </TableRow>
              {order.files && order.files.length > 0 && (
                <TableRow>
                  <TableCell className="font-semibold">Archivos</TableCell>
                  <TableCell>
                    {order.files.map((f, i) => (
                      <p key={i} className="text-sm text-slate">{f.filename}: {f.url}</p>
                    ))}
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>

        {history.length > 0 && (
          <div className="mt-3 card rounded-md border border-line bg-snow p-4">
            <h3 className="mb-3 text-[1.25rem] font-semibold">Historial de Estados</h3>
            <div className="space-y-3">
              {history.map((entry, index) => {
                const isCurrent = index === history.length - 1;
                return (
                  <div
                    key={entry.id}
                    className={`card rounded-md border border-line bg-snow p-4 transition-colors ${
                      isCurrent ? 'ring-2 ring-primary/50' : ''
                    }`}
                  >
                    <div className="flex items-start gap-3">
                      <div className="flex-shrink-0 w-10 h-10 flex items-center justify-center rounded-full bg-primary/10">
                        <Chip
                          label={statusLabel(entry.to_status)}
                          color={statusColor(entry.to_status) as any}
                          size="small"
                          variant="outlined"
                        />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-sm font-medium text-ink">{statusLabel(entry.to_status)}</p>
                          <p className="text-xs text-slate whitespace-nowrap">
                            {new Date(entry.created_at).toLocaleString()}
                          </p>
                        </div>
                        <p className="mt-1 text-sm text-slate">Por: {entry.changed_by_name}</p>
                        {entry.from_status !== entry.to_status && (
                          <p className="mt-1 text-xs text-slate">
                            Cambiado de <span className="font-medium">{statusLabel(entry.from_status)}</span> a <span className="font-medium">{statusLabel(entry.to_status)}</span>
                          </p>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {actions.length > 0 && (
          <div className="card rounded-md border border-line bg-snow p-4">
            <h3 className="mb-2 text-[1.25rem] font-semibold">Acciones</h3>
            <div className="flex gap-2">
              {actions.map((action) => {
                const disabled = isMutationPending
                  || (action.targetStatus === OrderStatuses.PRINTING && printingBlockedByMissingBudget);
                return (
                  <Button
                    key={action.targetStatus}
                    variant="contained"
                    color={action.color}
                    onClick={() => handleStatusAction(action.targetStatus)}
                    disabled={disabled}
                  >
                    {action.label}
                  </Button>
                );
              })}
            </div>
            {printingBlockedByMissingBudget && (
              <Alert severity="info" sx={{ mt: 2 }}>
                Generá un presupuesto antes de iniciar la impresión.
              </Alert>
            )}
            {statusMutation.isError && (
              <Alert severity="error" sx={{ mt: 2 }}>
                {statusMutation.error instanceof Error ? statusMutation.error.message : 'Error al actualizar el estado'}
              </Alert>
            )}
          </div>
        )}

        {!isProduct && (
          <div className="mt-3 card rounded-md border border-line bg-snow p-4">
            <div className="mb-2 flex items-center justify-between">
              <h3 className="text-[1.25rem] font-semibold">Presupuesto</h3>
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
              <BudgetBreakdown budget={budget} orderId={id} />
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
          </div>
        )}

        {order.type_of_delivery === 'Delivery' && (
          <div className="mt-3 card rounded-md border border-line bg-snow p-4">
            <div className="mb-2 flex items-center justify-between">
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
      </div>

      <BudgetForm
        open={budgetFormOpen}
        onClose={() => setBudgetFormOpen(false)}
        orderId={id}
        existingBudget={budget ?? null}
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
