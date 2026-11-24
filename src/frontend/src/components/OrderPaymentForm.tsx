'use client';

import { useId, useState, type FormEvent } from 'react';
import { useIsMutating, useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, InputAdornment, TextField } from '@mui/material';
import { ApiResponseError, updateOrderPayment, type Currency, type OrderDetail } from '@/app/api';
import { normalizeApiError } from '@/app/error-normalizer';
import { OrderStatuses } from '@/utils/order';

const amountFormat = new Intl.NumberFormat('es-AR', { maximumFractionDigits: 2 });

function parsePaymentAmount(draft: string): number | null {
  const normalized = draft.trim().replace(',', '.');
  if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(normalized)) return null;
  const [, fraction = ''] = normalized.split('.');
  if (fraction.replace(/0+$/, '').length > 2) return null;
  const amount = Number(normalized);
  return amount <= 9_999_999_999.99 ? amount : null;
}

export function isOrderPaymentReadOnly(status: string) {
  return status === OrderStatuses.NEW || status === OrderStatuses.CLOSED || status === OrderStatuses.CANCELLED;
}

interface PaymentDraft {
  orderId: string;
  value: string;
  currency: Currency;
  validationError?: string;
}

interface PaymentOptions {
  disabled?: boolean;
  onSaved?: () => void;
}

export function useOrderPayment(order: OrderDetail | undefined, { disabled, onSaved }: PaymentOptions = {}) {
  const queryClient = useQueryClient();
  const [paymentDraft, setPaymentDraft] = useState<PaymentDraft>();
  const mutationKey = ['order-payment', order?.id];
  const isSaving = useIsMutating({ mutationKey, exact: true }) > 0;
  const mutation = useMutation({
    mutationKey,
    mutationFn: ({ orderId, ...payload }: { orderId: string; paid_amount: number; currency: Currency }) =>
      updateOrderPayment(orderId, payload),
    onSuccess: async (payment, { orderId }) => {
      await queryClient.cancelQueries({ queryKey: ['order', orderId] });
      queryClient.setQueryData<OrderDetail>(['order', orderId], current => current && { ...current, ...payment });
      setPaymentDraft(current => current?.orderId === orderId ? undefined : current);
      onSaved?.();
      await queryClient.invalidateQueries({ queryKey: ['order', orderId] });
    },
    onError: async (error, { orderId }) => {
      if (error instanceof ApiResponseError && error.status === 409) {
        await queryClient.invalidateQueries({ queryKey: ['order', orderId] });
      }
    },
  });

  const draft = paymentDraft?.orderId === order?.id ? paymentDraft : undefined;
  const value = draft?.value ?? (order ? String(order.paid_amount) : '');
  const amount = parsePaymentAmount(value);
  const currencyChanged = !!draft && draft.currency !== order?.currency;
  const isDirty = !!draft && (amount !== order?.paid_amount || currencyChanged);
  const readOnly = !!order && isOrderPaymentReadOnly(order.status);
  const currentMutation = mutation.variables?.orderId === order?.id;
  const fieldDisabled = !!disabled || isSaving;
  const submitDisabled = fieldDisabled || readOnly || currencyChanged || !isDirty;
  const error = draft?.validationError || (currentMutation && mutation.isError
    ? normalizeApiError(mutation.error, 'No se pudo guardar el pago')
    : undefined);

  function updateDraft(nextValue: string) {
    if (!order) return;
    setPaymentDraft({ orderId: order.id, value: nextValue, currency: order.currency });
    mutation.reset();
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!order || submitDisabled) return;
    if (amount === null && draft) {
      setPaymentDraft({ ...draft, validationError: 'Ingresá un importe válido con hasta dos decimales.' });
      return;
    }
    if (amount === null) return;
    setPaymentDraft(current => current && { ...current, validationError: undefined });
    mutation.mutate({ orderId: order.id, paid_amount: amount, currency: order.currency });
  }

  return { value, isDirty, readOnly, isSaving, fieldDisabled, submitDisabled, currencyChanged, error, updateDraft, save };
}

export default function OrderPaymentForm({
  order, payment, inputId,
}: {
  order: OrderDetail;
  payment: ReturnType<typeof useOrderPayment>;
  inputId?: string;
}) {
  const fallbackInputId = useId();
  const percentageLabelId = useId();
  return (
    <div className="flex flex-wrap items-start gap-4">
      {payment.readOnly ? (
        <p className="min-w-[180px] flex-1 text-sm">
          Importe pagado <strong>{amountFormat.format(order.paid_amount)} {order.currency}</strong>
        </p>
      ) : (
        <form onSubmit={payment.save} className="flex min-w-[180px] flex-1 flex-col items-start gap-2 sm:flex-row sm:flex-wrap">
          <TextField
            id={inputId ?? fallbackInputId}
            label="Importe pagado"
            size="small"
            fullWidth
            className="sm:max-w-[240px]"
            value={payment.value}
            error={!!payment.error || payment.currencyChanged}
            helperText={payment.error || (payment.currencyChanged
              ? 'Revisá el importe en la moneda actual.'
              : 'Total recibido hasta ahora.')}
            onChange={(event) => payment.updateDraft(event.target.value)}
            disabled={payment.fieldDisabled}
            slotProps={{
              htmlInput: { inputMode: 'decimal' },
              input: { endAdornment: <InputAdornment position="end">{order.currency}</InputAdornment> },
              formHelperText: { role: 'status' },
            }}
          />
          <Button type="submit" variant="outlined" className="shrink-0" disabled={payment.submitDisabled}>
            Guardar pago
          </Button>
        </form>
      )}
      <dl className="ml-auto flex flex-wrap gap-3 text-sm">
        <div>
          <dt id={percentageLabelId} className="text-slate">Porcentaje pagado</dt>
          {order.payment_percentage === null ? (
            <dd className="font-semibold">Total final no disponible</dd>
          ) : (
            <dd
              role="meter"
              aria-labelledby={percentageLabelId}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={order.payment_percentage}
              aria-valuetext={`${amountFormat.format(order.payment_percentage)}%`}
              className="relative mt-1 flex h-[64px] w-[64px] items-center justify-center font-semibold"
            >
              <svg viewBox="0 0 48 48" className="absolute inset-0 h-full w-full -rotate-90" aria-hidden="true">
                <circle cx="24" cy="24" r="20" fill="none" stroke="var(--mui-palette-divider)" strokeWidth="5" />
                <circle
                  cx="24" cy="24" r="20" fill="none" stroke="var(--mui-palette-primary-main)"
                  strokeWidth="5" strokeLinecap="round" pathLength="100"
                  strokeDasharray={`${order.payment_percentage} 100`}
                />
              </svg>
              {amountFormat.format(order.payment_percentage)}%
            </dd>
          )}
        </div>
        {order.overpaid_amount !== null && order.overpaid_amount > 0 && (
          <div>
            <dt className="text-slate">Saldo a favor</dt>
            <dd className="font-semibold">{amountFormat.format(order.overpaid_amount)} {order.currency}</dd>
          </div>
        )}
      </dl>
    </div>
  );
}
