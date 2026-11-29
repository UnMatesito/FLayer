'use client';

import { useLayoutEffect, useRef, useState } from 'react';
import {
  Alert, Button, Chip, IconButton, InputAdornment, TextField,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import RemoveIcon from '@mui/icons-material/Remove';
import DeleteIcon from '@mui/icons-material/Delete';
import type { Product, LineItem } from '@/app/api';

const gridColumns = ['grid-cols-1', 'grid-cols-2', 'grid-cols-3', 'grid-cols-4'];

interface Props {
  products: Product[];
  lineItems: LineItem[];
  selectedIds: Set<string>;
  onAdd: (product: Product) => void;
  onUpdateQuantity: (productId: string, quantity: number, maxStock: number) => void;
  onRemove: (productId: string) => void;
}

export default function ProductSelector({
  products,
  lineItems,
  selectedIds,
  onAdd,
  onUpdateQuantity,
  onRemove,
}: Props) {
  const gridRef = useRef<HTMLDivElement>(null);
  const [columns, setColumns] = useState(1);
  const [firstProductIndex, setFirstProductIndex] = useState(0);

  useLayoutEffect(() => {
    const grid = gridRef.current;
    if (!grid) return;

    const updateColumns = () => {
      const width = grid.clientWidth;
      setColumns(1 + [400, 570, 760].filter((breakpoint) => width >= breakpoint).length);
    };

    updateColumns();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(updateColumns);
    observer.observe(grid);
    return () => observer.disconnect();
  }, []);

  const activeProducts = products.filter((product) => product.is_active);
  const pageSize = columns * 2;
  const pageCount = Math.ceil(activeProducts.length / pageSize);
  const page = Math.min(Math.floor(firstProductIndex / pageSize), Math.max(0, pageCount - 1));
  const pageStart = page * pageSize;

  return (
    <div ref={gridRef} className={`grid min-w-0 gap-2 ${gridColumns[columns - 1]}`}>
      {pageCount === 0 && <Alert severity="info" className="col-span-full">No hay productos activos.</Alert>}
      {activeProducts.slice(pageStart, pageStart + pageSize).map((product) => {
        const inCart = selectedIds.has(product.id);
        const cartItem = lineItems.find((item) => item.product_id === product.id);
        const outOfStock = product.stock_quantity < 1;
        return (
          <div
            key={product.id}
            className={`min-w-0 rounded-md border bg-snow ${
              inCart ? 'border-2 border-primary' : 'border-line'
            } ${outOfStock ? 'opacity-50' : ''}`}
          >
            <img
              src={product.image_url || '/placeholder.svg'}
              alt={product.name}
              className="h-[120px] w-full rounded-t-md object-cover"
            />
            <div className="p-2 pb-1">
              <h3 className="truncate text-sm font-semibold">
                {product.name}
              </h3>
              <div className="mt-0.5 flex flex-wrap items-center gap-1">
                <span className="text-[1.25rem] font-bold text-primary">
                  ${Number(product.price).toFixed(2)}
                </span>
                <Chip
                  label={outOfStock ? 'Sin stock' : `${product.stock_quantity} uds.`}
                  size="small"
                  color={product.stock_quantity <= 3 ? 'warning' : 'default'}
                />
              </div>
              {outOfStock ? (
                <Button variant="outlined" disabled size="small" sx={{ mt: 1 }} fullWidth>
                  Sin stock
                </Button>
              ) : inCart && cartItem ? (
                <div className="mt-1 flex flex-wrap items-center gap-1">
                  <IconButton
                    size="small"
                    onClick={() => onUpdateQuantity(product.id, cartItem.quantity - 1, product.stock_quantity)}
                  >
                    <RemoveIcon fontSize="small" />
                  </IconButton>
                  <TextField
                    type="number"
                    size="small"
                    value={cartItem.quantity}
                    onChange={(e) => {
                      const val = parseInt(e.target.value, 10);
                      if (!isNaN(val)) onUpdateQuantity(product.id, val, product.stock_quantity);
                    }}
                    slotProps={{
                      input: {
                        sx: { width: 60, textAlign: 'center' },
                        startAdornment: <InputAdornment position="start">×</InputAdornment>,
                      },
                    }}
                    sx={{ '& .MuiInputBase-input': { textAlign: 'center' } }}
                  />
                  <IconButton
                    size="small"
                    color="error"
                    onClick={() => onRemove(product.id)}
                  >
                    <DeleteIcon fontSize="small" />
                  </IconButton>
                </div>
              ) : (
                <Button
                  variant="contained"
                  size="small"
                  startIcon={<AddIcon />}
                  onClick={() => onAdd(product)}
                  sx={{ mt: 1 }}
                  fullWidth
                >
                  Agregar
                </Button>
              )}
            </div>
          </div>
        );
      })}
      {pageCount > 1 && (
        <nav aria-label="Paginación de productos" className="col-span-full flex items-center justify-center gap-1">
          <IconButton
            type="button"
            aria-label="Página anterior de productos"
            disabled={page === 0}
            onClick={() => setFirstProductIndex(pageStart - pageSize)}
          >
            <ChevronLeftIcon />
          </IconButton>
          <span aria-live="polite" className="text-sm tabular-nums text-slate">Página {page + 1} de {pageCount}</span>
          <IconButton
            type="button"
            aria-label="Página siguiente de productos"
            disabled={page === pageCount - 1}
            onClick={() => setFirstProductIndex(pageStart + pageSize)}
          >
            <ChevronRightIcon />
          </IconButton>
        </nav>
      )}
    </div>
  );
}
