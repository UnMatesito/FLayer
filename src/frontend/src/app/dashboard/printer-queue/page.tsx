'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Alert,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  IconButton,
  InputLabel,
  MenuItem,
  Select,
  TextField,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import CheckIcon from '@mui/icons-material/Check';
import CloseIcon from '@mui/icons-material/Close';
import DriveFileMoveIcon from '@mui/icons-material/DriveFileMove';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  createQueueItem,
  fetchPrinterQueue,
  moveQueueItem,
  updateQueueItemStatus,
  type PrinterQueue,
  type PrinterQueueItem,
} from '@/app/api';
import { normalizeApiError } from '@/app/error-normalizer';
import Pagination, { usePagination } from '@/components/Pagination';
import RightDrawer from '@/components/RightDrawer';
import { useDashboardFeedback } from '../feedback';

const ORDER_STORAGE_KEY = 'flayer-printer-queue-order:v1';
const SELECTED_PRINTER_KEY = 'flayer-printer-queue-selected-printer:v1';
const REMOVAL_ANIMATION_MS = 260;

type QueueOrderMemory = Record<string, string[]>;

function readOrderMemory(): QueueOrderMemory {
  if (typeof window === 'undefined') return {};
  try {
    const raw = window.localStorage.getItem(ORDER_STORAGE_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

function writeOrderMemory(memory: QueueOrderMemory) {
  try {
    window.localStorage.setItem(ORDER_STORAGE_KEY, JSON.stringify(memory));
  } catch {
    // localStorage is optional; default created_at order still works.
  }
}

function applySavedOrder(items: PrinterQueueItem[], savedIds: string[] | undefined): PrinterQueueItem[] {
  if (!savedIds?.length) return items;
  const byId = new Map(items.map((item) => [item.id, item]));
  const ordered = savedIds.map((id) => byId.get(id)).filter((item): item is PrinterQueueItem => Boolean(item));
  const known = new Set(ordered.map((item) => item.id));
  return [...ordered, ...items.filter((item) => !known.has(item.id))];
}

function pruneOrderMemory(memory: QueueOrderMemory, itemId: string): QueueOrderMemory {
  return Object.fromEntries(
    Object.entries(memory).map(([printerId, ids]) => [printerId, ids.filter((id) => id !== itemId)]),
  );
}

function SixDotGrabber({ onDragStart }: { onDragStart: () => void }) {
  return (
    <button
      type="button"
      draggable
      aria-label="Mover trabajo"
      onDragStart={onDragStart}
      className="grid h-[44px] w-[32px] cursor-grab grid-cols-2 place-items-center rounded-md border border-line bg-plate/50 transition active:cursor-grabbing active:scale-95"
    >
      {Array.from({ length: 6 }).map((_, index) => (
        <span key={index} className="h-[4px] w-[4px] rounded-full bg-slate" />
      ))}
    </button>
  );
}

function ManualItemDrawer({
  open,
  onClose,
  onSubmit,
  isPending,
  error,
}: {
  open: boolean;
  onClose: () => void;
  onSubmit: (title: string, notes: string) => void;
  isPending: boolean;
  error: string | null;
}) {
  const [title, setTitle] = useState('');
  const [notes, setNotes] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) {
      setTitle('');
      setNotes('');
      setLocalError(null);
    }
  }, [open]);

  const handleSubmit = () => {
    if (!title.trim()) {
      setLocalError('El título es obligatorio.');
      return;
    }
    onSubmit(title, notes);
  };

  return (
    <RightDrawer
      open={open}
      onClose={onClose}
      width={480}
      title="Agregar trabajo manual"
      footer={
        <>
          <Button onClick={onClose}>Cancelar</Button>
          <Button variant="contained" onClick={handleSubmit} disabled={isPending}>Agregar</Button>
        </>
      }
    >
      <div className="flex flex-col gap-2">
        {(localError || error) && <Alert severity="error">{localError || error}</Alert>}
        <TextField
          label="Título"
          value={title}
          onChange={(event) => {
            setTitle(event.target.value);
            setLocalError(null);
          }}
          fullWidth
          autoFocus
        />
        <TextField
          label="Notas"
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          fullWidth
          multiline
          minRows={3}
        />
      </div>
    </RightDrawer>
  );
}

export default function PrinterQueuePage() {
  const queryClient = useQueryClient();
  const feedback = useDashboardFeedback();
  const [selectedPrinterId, setSelectedPrinterId] = useState<string>('');
  const [orderMemory, setOrderMemory] = useState<QueueOrderMemory>({});
  const [draggedId, setDraggedId] = useState<string | null>(null);
  const [dropTargetId, setDropTargetId] = useState<string | null>(null);
  const [manualOpen, setManualOpen] = useState(false);
  const [moveItem, setMoveItem] = useState<PrinterQueueItem | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [exitingIds, setExitingIds] = useState<string[]>([]);

  const { data: board, isLoading, error } = useQuery({
    queryKey: ['printer-queue'],
    queryFn: fetchPrinterQueue,
  });

  useEffect(() => {
    setOrderMemory(readOrderMemory());
    try {
      const savedPrinter = window.localStorage.getItem(SELECTED_PRINTER_KEY);
      if (savedPrinter) setSelectedPrinterId(savedPrinter);
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    const printers = board?.printers ?? [];
    if (printers.length === 0) return;
    const selectedStillActive = printers.some((queue) => queue.printer.id === selectedPrinterId);
    if (!selectedStillActive) {
      const fallback = printers[0].printer.id;
      setSelectedPrinterId(fallback);
      try {
        window.localStorage.setItem(SELECTED_PRINTER_KEY, fallback);
      } catch {
        // ignore storage errors
      }
    }
  }, [board, selectedPrinterId]);

  const selectedQueue: PrinterQueue | undefined = board?.printers.find((queue) => queue.printer.id === selectedPrinterId)
    ?? board?.printers[0];
  const orderedItems = selectedQueue
    ? applySavedOrder(selectedQueue.items, orderMemory[selectedQueue.printer.id])
    : [];
  const pagination = usePagination(orderedItems.length, 10);
  const visibleItems = pagination.slice(orderedItems);

  useEffect(() => {
    pagination.setPage(0);
  }, [selectedQueue?.printer.id]);

  const invalidateQueue = () => {
    queryClient.invalidateQueries({ queryKey: ['printer-queue'] });
  };

  const animateOutThenRefresh = (itemId: string) => {
    setExitingIds((prev) => (prev.includes(itemId) ? prev : [...prev, itemId]));
    window.setTimeout(() => {
      setExitingIds((prev) => prev.filter((id) => id !== itemId));
      invalidateQueue();
    }, REMOVAL_ANIMATION_MS);
  };

  const createMutation = useMutation({
    mutationFn: createQueueItem,
    onSuccess: () => {
      setManualOpen(false);
      setMutationError(null);
      invalidateQueue();
      feedback.success('Trabajo agregado a la cola');
    },
    onError: (err: unknown) => setMutationError(normalizeApiError(err, 'No se pudo agregar a la cola')),
  });

  const moveMutation = useMutation({
    mutationFn: ({ itemId, printerId }: { itemId: string; printerId: string }) => moveQueueItem(itemId, printerId),
    onSuccess: (item) => {
      const next = pruneOrderMemory(orderMemory, item.id);
      setOrderMemory(next);
      writeOrderMemory(next);
      setMoveItem(null);
      setMutationError(null);
      animateOutThenRefresh(item.id);
      feedback.success('Trabajo movido');
    },
    onError: (err: unknown) => setMutationError(normalizeApiError(err, 'No se pudo mover el trabajo')),
  });

  const statusMutation = useMutation({
    mutationFn: ({ itemId, status }: { itemId: string; status: 'done' | 'cancelled' }) => updateQueueItemStatus(itemId, status),
    onSuccess: (item) => {
      const next = pruneOrderMemory(orderMemory, item.id);
      setOrderMemory(next);
      writeOrderMemory(next);
      setMutationError(null);
      animateOutThenRefresh(item.id);
      feedback.success(item.status === 'done' ? 'Trabajo completado' : 'Trabajo cancelado');
    },
    onError: (err: unknown) => setMutationError(normalizeApiError(err, 'No se pudo actualizar la cola')),
  });

  const handlePrinterChange = (printerId: string) => {
    setSelectedPrinterId(printerId);
    try {
      window.localStorage.setItem(SELECTED_PRINTER_KEY, printerId);
    } catch {
      // ignore storage errors
    }
  };

  const saveItemOrder = (items: PrinterQueueItem[]) => {
    if (!selectedQueue) return;
    const next = { ...orderMemory, [selectedQueue.printer.id]: items.map((item) => item.id) };
    setOrderMemory(next);
    writeOrderMemory(next);
  };

  const handleDropOnItem = (targetId: string) => {
    if (!draggedId || draggedId === targetId) {
      setDraggedId(null);
      setDropTargetId(null);
      return;
    }
    const current = orderedItems;
    const dragged = current.find((item) => item.id === draggedId);
    if (!dragged) return;
    const withoutDragged = current.filter((item) => item.id !== draggedId);
    const targetIndex = withoutDragged.findIndex((item) => item.id === targetId);
    const next = [...withoutDragged];
    next.splice(targetIndex, 0, dragged);
    saveItemOrder(next);
    setDraggedId(null);
    setDropTargetId(null);
  };

  if (isLoading) {
    return <div className="flex justify-center p-4"><CircularProgress /></div>;
  }

  if (error) {
    return <Alert severity="error">{error instanceof Error ? error.message : 'No se pudo cargar la cola'}</Alert>;
  }

  if (!board || board.printers.length === 0) {
    return (
      <div className="card rounded-md border border-line bg-snow p-4">
        <h2 className="text-[1.6rem] font-bold leading-[1.15] tracking-[-0.01em]">Cola de impresión</h2>
        <p className="mt-1 text-sm text-slate">Registrá una impresora activa para empezar a organizar la cola.</p>
        <Button component={Link} href="/dashboard/printers" variant="contained" sx={{ mt: 2 }}>
          Ir a impresoras
        </Button>
      </div>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-3">
      <div className="flex flex-col gap-2 rounded-md border border-line bg-snow p-3 md:flex-row md:items-center md:justify-between">
        <div>
          <p className="font-mono text-xs uppercase tracking-[0.14em] text-slate">Cola universal</p>
          <h2 className="text-[1.7rem] font-bold leading-[1.1] tracking-[-0.02em]">Cola de impresión</h2>
          <p className="text-sm text-slate">Ordená trabajos de pedidos en printing y tareas manuales por impresora.</p>
        </div>
        <FormControl sx={{ minWidth: { xs: '100%', md: 260 } }}>
          <InputLabel id="printer-queue-printer-label">Impresora</InputLabel>
          <Select
            labelId="printer-queue-printer-label"
            label="Impresora"
            value={selectedQueue?.printer.id ?? ''}
            onChange={(event) => handlePrinterChange(event.target.value)}
          >
            {board.printers.map((queue) => (
              <MenuItem key={queue.printer.id} value={queue.printer.id}>{queue.printer.name}</MenuItem>
            ))}
          </Select>
        </FormControl>
      </div>

      {mutationError && <Alert severity="error" onClose={() => setMutationError(null)}>{mutationError}</Alert>}

      <section className="rounded-[18px] border border-line bg-plate/40 p-2 md:p-3">
        <div className="mb-2 flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-slate">Impresora seleccionada</p>
            <h3 className="text-[1.35rem] font-semibold leading-tight">{selectedQueue?.printer.name}</h3>
          </div>
          <div className="flex flex-wrap gap-1">
            <Button startIcon={<AddIcon />} variant="outlined" size="small" onClick={() => setManualOpen(true)}>
              Trabajo manual
            </Button>
          </div>
        </div>

        {orderedItems.length === 0 ? (
          <div className="rounded-xl border border-dashed border-line bg-snow p-5 text-center">
            <p className="text-sm font-semibold">Esta impresora no tiene trabajos en cola.</p>
            <p className="mt-0.5 text-sm text-slate">Agregá un trabajo manual o iniciá una impresión desde el pedido.</p>
          </div>
        ) : (
          <div className="flex flex-col gap-1.5" aria-label="Trabajos en cola">
            {visibleItems.map((item, index) => {
              const absoluteIndex = pagination.page * pagination.rowsPerPage + index;
              return (
              <article
                key={item.id}
                draggable={false}
                onDragOver={(event) => {
                  event.preventDefault();
                  setDropTargetId(item.id);
                }}
                onDrop={() => handleDropOnItem(item.id)}
                className={`group flex min-h-[88px] items-center gap-2 rounded-xl border bg-snow p-2 shadow-sm transition-all duration-200 ease-out ${
                  draggedId === item.id ? 'scale-[0.99] opacity-60 shadow-lg' : 'opacity-100'
                } ${exitingIds.includes(item.id) ? 'translate-x-3 opacity-0' : ''} ${
                  dropTargetId === item.id && draggedId !== item.id
                    ? 'translate-y-[2px] border-primary shadow-md ring-2 ring-primary/20'
                    : 'border-line'
                }`}
              >
                <div className="flex flex-col items-center gap-0.5">
                  <span className="font-mono text-xs text-slate">{String(absoluteIndex + 1).padStart(2, '0')}</span>
                  <SixDotGrabber onDragStart={() => setDraggedId(item.id)} />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="mb-0.5 flex flex-wrap items-center gap-1">
                    <Chip size="small" label={item.source === 'order' ? 'Pedido' : 'Manual'} color={item.source === 'order' ? 'primary' : 'default'} />
                    {item.customer_name && <span className="text-xs font-semibold text-slate">{item.customer_name}</span>}
                  </div>
                  <h4 className="truncate text-[1.05rem] font-semibold leading-tight">{item.title}</h4>
                  <p className="line-clamp-2 text-sm text-slate">{item.order_description || item.notes || 'Sin notas'}</p>
                </div>
                <div className="flex shrink-0 items-center gap-0.5">
                  <IconButton aria-label="Mover a otra impresora" size="small" onClick={() => setMoveItem(item)}>
                    <DriveFileMoveIcon fontSize="small" />
                  </IconButton>
                  <IconButton aria-label="Completar trabajo" size="small" color="success" onClick={() => statusMutation.mutate({ itemId: item.id, status: 'done' })}>
                    <CheckIcon fontSize="small" />
                  </IconButton>
                  <IconButton aria-label="Cancelar trabajo" size="small" color="error" onClick={() => statusMutation.mutate({ itemId: item.id, status: 'cancelled' })}>
                    <CloseIcon fontSize="small" />
                  </IconButton>
                </div>
              </article>
              );
            })}
          </div>
        )}
        {orderedItems.length > 0 && (
          <div className="mt-2 rounded-xl border border-line bg-snow">
            <Pagination
              count={orderedItems.length}
              page={pagination.page}
              onPageChange={pagination.setPage}
              rowsPerPage={pagination.rowsPerPage}
              onRowsPerPageChange={pagination.onRowsPerPageChange}
            />
          </div>
        )}
      </section>

      <ManualItemDrawer
        open={manualOpen}
        onClose={() => setManualOpen(false)}
        onSubmit={(title, notes) => selectedQueue && createMutation.mutate({ printer_id: selectedQueue.printer.id, title, notes })}
        isPending={createMutation.isPending}
        error={manualOpen ? mutationError : null}
      />
      <Dialog open={Boolean(moveItem)} onClose={() => setMoveItem(null)} fullWidth maxWidth="xs">
        <DialogTitle>Mover trabajo</DialogTitle>
        <DialogContent className="flex flex-col gap-2 pt-2">
          {mutationError && <Alert severity="error">{mutationError}</Alert>}
          <FormControl fullWidth>
            <InputLabel id="move-printer-label">Impresora destino</InputLabel>
            <Select
              labelId="move-printer-label"
              label="Impresora destino"
              value=""
              onChange={(event) => moveItem && moveMutation.mutate({ itemId: moveItem.id, printerId: event.target.value })}
            >
              <MenuItem value="" disabled>Seleccionar impresora</MenuItem>
              {board.printers
                .filter((queue) => queue.printer.id !== moveItem?.printer_id)
                .map((queue) => (
                  <MenuItem key={queue.printer.id} value={queue.printer.id}>{queue.printer.name}</MenuItem>
                ))}
            </Select>
          </FormControl>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setMoveItem(null)}>Cerrar</Button>
        </DialogActions>
      </Dialog>
    </div>
  );
}
