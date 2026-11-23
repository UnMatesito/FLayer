'use client';

export enum OrderStatuses {
  NEW = 'new',
  QUOTING = 'quoting',
  PRINTING = 'printing',
  READY = 'ready',
  DELIVERED = 'delivered',
  CLOSED = 'closed',
  CANCELLED = 'cancelled',
}

export type OrderStatus = 'new' | 'quoting' | 'printing' | 'ready' | 'delivered' | 'closed' | 'cancelled' | OrderStatuses;

export const PRINT_STATUS_TRANSITIONS: Record<string, string[]> = {
  [OrderStatuses.NEW]: [OrderStatuses.QUOTING, OrderStatuses.CANCELLED],
  [OrderStatuses.QUOTING]: [OrderStatuses.PRINTING, OrderStatuses.CANCELLED],
  [OrderStatuses.PRINTING]: [OrderStatuses.READY, OrderStatuses.CANCELLED],
  [OrderStatuses.READY]: [OrderStatuses.DELIVERED, OrderStatuses.CANCELLED],
  [OrderStatuses.DELIVERED]: [],
  [OrderStatuses.CLOSED]: [],
  [OrderStatuses.CANCELLED]: [],
};

export const PRODUCT_STATUS_TRANSITIONS: Record<string, string[]> = {
  [OrderStatuses.NEW]: [OrderStatuses.READY, OrderStatuses.CANCELLED],
  [OrderStatuses.READY]: [OrderStatuses.DELIVERED, OrderStatuses.CANCELLED],
  [OrderStatuses.DELIVERED]: [],
  [OrderStatuses.CLOSED]: [],
  [OrderStatuses.CANCELLED]: [],
};

export function getStatusTransitions(workType: string): Record<string, string[]> {
  return workType === 'product' ? PRODUCT_STATUS_TRANSITIONS : PRINT_STATUS_TRANSITIONS;
}

/** Violet used for the "Entregado" status across chips and charts. */
export const DELIVERED_COLOR = '#7c3aed';

export function statusColor(status: string): 'info' | 'warning' | 'success' | 'error' | 'default' {
  switch (status) {
    case OrderStatuses.NEW: return 'info';
    case OrderStatuses.QUOTING: return 'warning';
    case OrderStatuses.PRINTING: return 'info';
    case OrderStatuses.READY: return 'success';
    case OrderStatuses.DELIVERED: return 'default';
    case OrderStatuses.CANCELLED: return 'error';
    default: return 'default';
  }
}

/**
 * Returns an MUI `sx` override that renders the "Entregado" chip in violet.
 * Pass directly to the `sx` prop of a `<Chip>`. Returns `{}` for all other statuses.
 */
export function statusChipSx(status: string, variant: 'filled' | 'outlined' = 'filled') {
  if (status !== OrderStatuses.DELIVERED) return {};
  if (variant === 'outlined') {
    return {
      color: DELIVERED_COLOR,
      borderColor: DELIVERED_COLOR,
    };
  }
  return {
    bgcolor: DELIVERED_COLOR,
    color: '#fff',
    '&.MuiChip-root': { bgcolor: DELIVERED_COLOR },
  };
}

export function statusLabel(status: string): string {
  switch (status) {
    case OrderStatuses.NEW: return 'Nuevo';
    case OrderStatuses.QUOTING: return 'Presupuestando';
    case OrderStatuses.PRINTING: return 'Imprimiendo';
    case OrderStatuses.READY: return 'Listo';
    case OrderStatuses.DELIVERED: return 'Entregado';
    case OrderStatuses.CLOSED: return 'Cerrado';
    case OrderStatuses.CANCELLED: return 'Cancelado';
    default: return status;
  }
}

export function workTypeLabel(workType: string): string {
  switch (workType) {
    case 'impresion_3d': return 'Impresión 3D';
    case 'diseno_3d': return 'Diseño 3D';
    case 'product': return 'Producto';
    default: return workType;
  }
}

export interface StatusAction {
  label: string;
  targetStatus: string;
  color: 'primary' | 'error' | 'success';
}

const CLOSE_ORDER_ACTION: StatusAction = {
  label: 'Cerrar pedido',
  targetStatus: OrderStatuses.CLOSED,
  color: 'primary',
};

export function getStatusActions(workType: string): Record<string, StatusAction[]> {
  if (workType === 'product') {
    return {
      [OrderStatuses.NEW]: [
        { label: 'Marcar como Listo', targetStatus: OrderStatuses.READY, color: 'success' },
        { label: 'Cancelar', targetStatus: OrderStatuses.CANCELLED, color: 'error' },
      ],
      [OrderStatuses.READY]: [
        { label: 'Marcar como Entregado', targetStatus: OrderStatuses.DELIVERED, color: 'success' },
        { label: 'Cancelar', targetStatus: OrderStatuses.CANCELLED, color: 'error' },
      ],
      [OrderStatuses.DELIVERED]: [CLOSE_ORDER_ACTION],
      [OrderStatuses.CANCELLED]: [],
    };
  }
  return {
    [OrderStatuses.NEW]: [
      { label: 'Presupuestar', targetStatus: OrderStatuses.QUOTING, color: 'primary' },
      { label: 'Cancelar', targetStatus: OrderStatuses.CANCELLED, color: 'error' },
    ],
    [OrderStatuses.QUOTING]: [
      { label: 'Iniciar impresión', targetStatus: OrderStatuses.PRINTING, color: 'primary' },
      { label: 'Cancelar', targetStatus: OrderStatuses.CANCELLED, color: 'error' },
    ],
    [OrderStatuses.PRINTING]: [
      { label: 'Marcar como Listo', targetStatus: OrderStatuses.READY, color: 'success' },
      { label: 'Cancelar', targetStatus: OrderStatuses.CANCELLED, color: 'error' },
    ],
    [OrderStatuses.READY]: [
      { label: 'Marcar como Entregado', targetStatus: OrderStatuses.DELIVERED, color: 'success' },
      { label: 'Cancelar', targetStatus: OrderStatuses.CANCELLED, color: 'error' },
    ],
    [OrderStatuses.DELIVERED]: [CLOSE_ORDER_ACTION],
    [OrderStatuses.CANCELLED]: [],
  };
}

export type WorkType = 'impresion_3d' | 'diseno_3d' | 'product';
