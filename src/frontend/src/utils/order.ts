'use client';

export enum OrderStatuses {
  NEW = 'new',
  QUOTING = 'quoting',
  PRINTING = 'printing',
  READY = 'ready',
  DELIVERED = 'delivered',
  CANCELLED = 'cancelled',
}

export type OrderStatus = 'new' | 'quoting' | 'printing' | 'ready' | 'delivered' | 'cancelled' | OrderStatuses;

export const PRINT_STATUS_TRANSITIONS: Record<string, string[]> = {
  [OrderStatuses.NEW]: [OrderStatuses.QUOTING, OrderStatuses.CANCELLED],
  [OrderStatuses.QUOTING]: [OrderStatuses.PRINTING, OrderStatuses.CANCELLED],
  [OrderStatuses.PRINTING]: [OrderStatuses.READY, OrderStatuses.CANCELLED],
  [OrderStatuses.READY]: [OrderStatuses.DELIVERED, OrderStatuses.CANCELLED],
  [OrderStatuses.DELIVERED]: [],
  [OrderStatuses.CANCELLED]: [],
};

export const PRODUCT_STATUS_TRANSITIONS: Record<string, string[]> = {
  [OrderStatuses.NEW]: [OrderStatuses.READY, OrderStatuses.CANCELLED],
  [OrderStatuses.READY]: [OrderStatuses.DELIVERED, OrderStatuses.CANCELLED],
  [OrderStatuses.DELIVERED]: [],
  [OrderStatuses.CANCELLED]: [],
};

export function getStatusTransitions(workType: string): Record<string, string[]> {
  return workType === 'product' ? PRODUCT_STATUS_TRANSITIONS : PRINT_STATUS_TRANSITIONS;
}

export function statusColor(status: string): 'info' | 'warning' | 'success' | 'error' | 'default' {
  switch (status) {
    case OrderStatuses.NEW: return 'info';
    case OrderStatuses.QUOTING: return 'warning';
    case OrderStatuses.PRINTING: return 'info';
    case OrderStatuses.READY: return 'success';
    case OrderStatuses.DELIVERED: return 'success';
    case OrderStatuses.CANCELLED: return 'error';
    default: return 'default';
  }
}

export function statusLabel(status: string): string {
  switch (status) {
    case OrderStatuses.NEW: return 'Nuevo';
    case OrderStatuses.QUOTING: return 'Presupuestando';
    case OrderStatuses.PRINTING: return 'Imprimiendo';
    case OrderStatuses.READY: return 'Listo';
    case OrderStatuses.DELIVERED: return 'Entregado';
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
      [OrderStatuses.DELIVERED]: [],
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
    [OrderStatuses.DELIVERED]: [],
    [OrderStatuses.CANCELLED]: [],
  };
}

export type WorkType = 'impresion_3d' | 'diseno_3d' | 'product';
