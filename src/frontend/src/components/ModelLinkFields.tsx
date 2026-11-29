'use client';

import { useRef, useState } from 'react';
import { Button, TextField } from '@mui/material';

const FIELD_NAME = 'model_links';

export function getModelLinks(form: HTMLFormElement) {
  return new FormData(form).getAll(FIELD_NAME)
    .map((value) => String(value).trim())
    .filter(Boolean);
}

export function isValidModelLink(link: string) {
  return link.length <= 2048
    && !/\s/.test(link)
    && /^https?:\/\//i.test(link)
    && URL.canParse(link);
}

export default function ModelLinkFields() {
  const [fields, setFields] = useState([0]);
  const nextId = useRef(1);

  return (
    <div className="flex flex-col items-start gap-1">
      {fields.map((id, index) => (
        <div key={id} className="flex w-full items-center gap-1">
          <TextField
            label={index === 0 ? 'Enlace al modelo (opcional)' : `Enlace al modelo ${index + 1} (opcional)`}
            name={FIELD_NAME}
            type="url"
            fullWidth
          />
          <Button
            type="button"
            aria-label={`Quitar enlace al modelo ${index + 1}`}
            onClick={() => setFields((previous) => previous.filter((field) => field !== id))}
          >
            Quitar
          </Button>
        </div>
      ))}
      <Button type="button" onClick={() => {
        const id = nextId.current++;
        setFields((previous) => [...previous, id]);
      }}>
        Agregar enlace
      </Button>
    </div>
  );
}
