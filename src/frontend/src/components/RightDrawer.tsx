'use client';

import { useId } from 'react';
import type { ReactNode } from 'react';
import Drawer from '@mui/material/Drawer';

interface RightDrawerProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  width?: number;
  summary?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}

export default function RightDrawer({
  open,
  onClose,
  title,
  subtitle,
  width = 460,
  summary,
  footer,
  children,
}: RightDrawerProps) {
  const titleId = useId();

  return (
    <Drawer
      anchor="right"
      open={open}
      onClose={onClose}
      sx={{
        zIndex: (theme) => theme.zIndex.drawer + 2,
      }}
      slotProps={{
        backdrop: {
          sx: {
            backdropFilter: 'blur(6px)',
            WebkitBackdropFilter: 'blur(6px)',
          },
        },
        paper: {
          'aria-labelledby': titleId,
          sx: {
            width: { xs: '100vw', sm: width },
            maxWidth: '100vw',
            borderLeft: '1px solid',
            borderColor: 'divider',
          },
        },
      }}
    >
      <div className="flex h-full flex-col">
        <div className="border-b border-line px-3 py-2">
          <h3 id={titleId} className="text-[1.15rem] font-semibold">{title}</h3>
          {subtitle && <p className="text-sm text-slate">{subtitle}</p>}
        </div>
        <div className="flex-1 overflow-y-auto p-3">{children}</div>
        {summary && <div className="border-t border-line bg-canvas px-3 py-2">{summary}</div>}
        {footer && <div className="flex justify-end gap-1 border-t border-line p-2">{footer}</div>}
      </div>
    </Drawer>
  );
}
