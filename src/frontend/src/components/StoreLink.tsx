'use client';

import { useRef, useState } from 'react';
import {
  Alert,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  Snackbar,
  TextField,
} from '@mui/material';
import ContentCopyIcon from '@mui/icons-material/ContentCopy';
import RefreshIcon from '@mui/icons-material/Refresh';
import ShareIcon from '@mui/icons-material/Share';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { createStoreToken, fetchStoreToken, regenerateStoreToken } from '@/app/api';

export default function StoreLink() {
  const queryClient = useQueryClient();
  const [copied, setCopied] = useState(false);
  const [copying, setCopying] = useState(false);
  const [error, setError] = useState('');
  const [confirmRotation, setConfirmRotation] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const { data, isLoading, isError } = useQuery({
    queryKey: ['store-token'],
    queryFn: fetchStoreToken,
  });

  const createMutation = useMutation({ mutationFn: createStoreToken });

  const regenerateMutation = useMutation({
    mutationFn: regenerateStoreToken,
    onSuccess: (newData) => {
      queryClient.setQueryData(['store-token'], newData);
      setConfirmRotation(false);
      setError('');
    },
    onError: () => setError('No se pudieron revocar los enlaces anteriores. Intentá de nuevo.'),
  });

  const copyToClipboard = async () => {
    if (copying || regenerateMutation.isPending) return;
    setCopying(true);
    setCopied(false);
    setError('');
    try {
      const newData = await createMutation.mutateAsync();
      queryClient.setQueryData(['store-token'], newData);
      try {
        await navigator.clipboard.writeText(newData.url);
        setCopied(true);
      } catch {
        if (inputRef.current) {
          inputRef.current.value = newData.url;
          inputRef.current.select();
        }
        setError('No se pudo copiar el enlace. Seleccioná la URL visible para copiarla manualmente.');
      }
    } catch {
      setError('No se pudo crear un enlace nuevo. Intentá de nuevo.');
    } finally {
      setCopying(false);
    }
  };

  return (
    <div className="card rounded-md border border-line bg-snow p-4">
      <div className="flex flex-col gap-2">
        <div className="flex items-center gap-1">
          <ShareIcon color="primary" />
          <h3 className="text-[1.25rem] font-semibold">
            Formulario de pedidos
          </h3>
        </div>

        <p className="text-sm text-slate">
          Cada vez que copies, se creará un enlace nuevo para compartir con otro cliente.
          Cada enlace vence 2 horas después de crearse.
        </p>

        {isLoading ? (
          <div className="flex justify-center py-4">
            <CircularProgress size={24} />
          </div>
        ) : isError ? (
          <p className="text-sm text-error">
            Error al cargar el link.
          </p>
        ) : data ? (
          <>
            {error && <Alert severity="error">{error}</Alert>}
            <TextField
              id="store-url"
              inputRef={inputRef}
              value={data.url}
              size="small"
              fullWidth
              sx={{
                '& .MuiInputBase-root': {
                  fontFamily: 'monospace',
                  fontSize: '0.85rem',
                },
              }}
              slotProps={{
                input: {
                  readOnly: true,
                  endAdornment: (
                    <IconButton
                      onClick={copyToClipboard}
                      size="small"
                      aria-label="Copiar enlace del formulario"
                      disabled={copying || regenerateMutation.isPending}
                    >
                      <ContentCopyIcon fontSize="small" />
                    </IconButton>
                  ),
                },
              }}
            />
            <div className="flex gap-2">
              <Button
                variant="contained"
                size="small"
                startIcon={<ContentCopyIcon />}
                onClick={copyToClipboard}
                disabled={copying || regenerateMutation.isPending}
              >
                {copying ? 'Creando enlace...' : copied ? 'Copiado' : 'Copiar link'}
              </Button>
              <Button
                variant="outlined"
                size="small"
                startIcon={<RefreshIcon />}
                onClick={() => setConfirmRotation(true)}
                disabled={copying || regenerateMutation.isPending}
              >
                Revocar enlaces anteriores
              </Button>
            </div>
          </>
        ) : null}
      </div>

      <Dialog open={confirmRotation} onClose={() => !regenerateMutation.isPending && setConfirmRotation(false)}>
        <DialogTitle>Revocar enlaces anteriores</DialogTitle>
        <DialogContent>
          Los enlaces que ya compartiste dejarán de funcionar. Se creará uno nuevo para compartir.
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmRotation(false)} disabled={regenerateMutation.isPending}>
            Cancelar
          </Button>
          <Button
            variant="contained"
            onClick={() => regenerateMutation.mutate()}
            disabled={regenerateMutation.isPending}
          >
            {regenerateMutation.isPending ? 'Revocando...' : 'Revocar y crear enlace'}
          </Button>
        </DialogActions>
      </Dialog>

      <Snackbar
        open={copied}
        autoHideDuration={2000}
        onClose={() => setCopied(false)}
        message="Link copiado al portapapeles"
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      />
    </div>
  );
}
