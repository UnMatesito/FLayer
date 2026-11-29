'use client';

import { useEffect, useState } from 'react';
import { Button, CircularProgress } from '@mui/material';
import AttachFileIcon from '@mui/icons-material/AttachFile';
import FileDownloadOutlinedIcon from '@mui/icons-material/FileDownloadOutlined';
import PhotoOutlinedIcon from '@mui/icons-material/PhotoOutlined';
import ViewInArOutlinedIcon from '@mui/icons-material/ViewInArOutlined';
import { useMutation, useQuery } from '@tanstack/react-query';
import { downloadOrderAttachment, type OrderDetail } from '@/app/api';

type Attachment = NonNullable<OrderDetail['files']>[number];

function AttachmentTile({ orderId, index, file }: {
  orderId: string;
  index: number;
  file: Attachment;
}) {
  const isPhoto = file.kind === 'reference_image';
  const previewQuery = useQuery({
    queryKey: ['order-attachment', orderId, index, file.storage_key],
    queryFn: () => downloadOrderAttachment(orderId, index),
    enabled: isPhoto && Boolean(file.storage_key),
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
  });
  const [preview, setPreview] = useState<string | null>(null);

  useEffect(() => {
    if (!previewQuery.data) return;

    const url = URL.createObjectURL(previewQuery.data);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [previewQuery.data]);

  const download = useMutation({
    mutationFn: async () => {
      const blob = previewQuery.data ?? await downloadOrderAttachment(orderId, index);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = file.filename;
      anchor.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 0);
    },
  });
  const FileIcon = isPhoto ? PhotoOutlinedIcon : file.kind === 'model' ? ViewInArOutlinedIcon : AttachFileIcon;

  return (
    <li className="min-w-0 overflow-hidden rounded-md border border-line">
      <div className="flex aspect-square items-center justify-center overflow-hidden bg-canvas text-slate">
        {preview ? (
          <img src={preview} alt={`Referencia ${file.filename}`} className="h-full w-full object-cover"
            onError={() => setPreview(null)} />
        ) : previewQuery.isLoading ? (
          <CircularProgress size={22} aria-label="Cargando vista previa" />
        ) : (
          <FileIcon fontSize="large" />
        )}
      </div>
      <div className="space-y-0.5 p-1">
        <p title={file.filename} className="line-clamp-2 break-all text-xs font-medium">{file.filename}</p>
        {file.storage_key ? (
          <Button
            size="small"
            startIcon={<FileDownloadOutlinedIcon />}
            className="min-w-0 px-0"
            aria-label={`Descargar ${file.filename}`}
            disabled={download.isPending}
            onClick={() => download.mutate()}
          >
            Descargar
          </Button>
        ) : file.url && (
          <p className="break-all text-xs text-slate">{file.url}</p>
        )}
        {download.isError && <p role="alert" className="text-xs text-error">No se pudo descargar el archivo.</p>}
      </div>
    </li>
  );
}

const groups = [
  { kind: 'model', label: 'Modelos' },
  { kind: 'reference_image', label: 'Fotos de referencia' },
  { kind: undefined, label: 'Otros archivos' },
] as const;

export default function OrderAttachments({ orderId, files }: {
  orderId: string;
  files: Attachment[];
}) {
  const entries = files.map((file, index) => ({ file, index }));

  return (
    <section aria-label="Archivos" className="mt-3 space-y-2 border-t border-line pt-2">
      <h3 className="text-[1.25rem] font-semibold">Archivos</h3>
      {groups.map(({ kind, label }) => {
        const group = entries.filter(({ file }) => file.kind === kind);
        if (!group.length) return null;

        return (
          <section key={label} aria-label={label}>
            <h4 className="mb-1 text-sm font-semibold">{label}</h4>
            <ul className="grid grid-cols-[repeat(2,minmax(0,8rem))] gap-1.5 sm:grid-cols-[repeat(3,minmax(0,8rem))]">
              {group.map(({ file, index }) => (
                <AttachmentTile key={`${orderId}-${file.storage_key ?? file.filename}-${index}`}
                  orderId={orderId} file={file} index={index} />
              ))}
            </ul>
          </section>
        );
      })}
    </section>
  );
}
