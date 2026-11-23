'use client';

import { useId, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Alert, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, IconButton,
} from '@mui/material';
import PaymentsOutlinedIcon from '@mui/icons-material/PaymentsOutlined';
import { fetchOrderDetail } from '@/app/api';
import { useDashboardFeedback } from '@/app/dashboard/feedback';
import { normalizeApiError } from '@/app/error-normalizer';
import OrderPaymentForm, { isOrderPaymentReadOnly, useOrderPayment } from '@/components/OrderPaymentForm';
import { OrderStatuses } from '@/utils/order';

function OrderRowPaymentEditor({ orderId, onClose }: { orderId: string; onClose: () => void }) {
  const titleId = useId();
  const feedback = useDashboardFeedback();
  const detail = useQuery({
    queryKey: ['order', orderId],
    queryFn: () => fetchOrderDetail(orderId),
    retry: false,
    refetchOnMount: 'always',
  });
  const payment = useOrderPayment(detail.data, {
    disabled: detail.isFetching || detail.isError,
    onSaved: () => feedback.success('Pago guardado'),
  });
  return (
    <Dialog
      open
      onClose={onClose}
      onClick={(event) => event.stopPropagation()}
      aria-labelledby={titleId}
      fullWidth
      maxWidth="sm"
      slotProps={{ paper: { sx: { m: { xs: 1.5, sm: 4 }, width: { xs: 'calc(100% - 24px)', sm: '100%' } } } }}
    >
      <DialogTitle id={titleId}>Pago del pedido</DialogTitle>
      <DialogContent>
        {(detail.isPending || (detail.isFetching && !detail.isFetchedAfterMount)) && (
          <div className="flex justify-center p-2">
            <CircularProgress size={24} aria-label="Cargando pago" />
          </div>
        )}
        {detail.isError && (
          <Alert
            severity="error"
            action={<Button color="inherit" size="small" onClick={() => void detail.refetch()}>Reintentar</Button>}
          >
            {normalizeApiError(detail.error, 'No se pudo cargar el pedido')}
          </Alert>
        )}
        {detail.data && detail.isFetchedAfterMount && (
          <>
            <p className="mb-2 text-sm text-slate">{detail.data.customer_name} · #{orderId.slice(0, 8)}</p>
            <OrderPaymentForm order={detail.data} payment={payment} />
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cerrar</Button>
      </DialogActions>
    </Dialog>
  );
}

export default function OrderRowPaymentAction({ orderId, status }: { orderId: string; status: string }) {
  const [open, setOpen] = useState(false);
  if (status === OrderStatuses.NEW) return null;

  const label = isOrderPaymentReadOnly(status) ? 'Ver pago' : 'Registrar pago';

  return (
    <>
      <IconButton
        aria-label={`${label} del pedido ${orderId.slice(0, 8)}`}
        aria-haspopup="dialog"
        title={label}
        size="small"
        onClick={(event) => {
          event.stopPropagation();
          event.currentTarget.focus({ preventScroll: true });
          setOpen(true);
        }}
      >
        <PaymentsOutlinedIcon fontSize="small" />
      </IconButton>
      {open && <OrderRowPaymentEditor key={orderId} orderId={orderId} onClose={() => setOpen(false)} />}
    </>
  );
}
