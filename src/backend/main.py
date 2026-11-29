from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from backend.api.auth import router as auth_router
from backend.api.budget import router as budget_router
from backend.api.dashboard import router as dashboard_router
from backend.api.order_status import router as order_status_router
from backend.api.orders import router as orders_router
from backend.api.printers import router as printers_router
from backend.api.printer_queue import router as printer_queue_router
from backend.api.products import router as products_router
from backend.api.reports import router as reports_router
from backend.api.stock import router as stock_router
from backend.api.store_token import router as store_token_router

app = FastAPI(title="Flayer", version="0.1.0")


class UploadStaticFiles(StaticFiles):
    """Static mount for user uploads with hardened response headers.

    Favicons may be SVG/ICO/GIF/AVIF, so a stored file must never execute
    scripts when opened directly (`sandbox`), must not be sniffed into another
    type (`nosniff`) and must not be readable cross-origin (`CORP`).
    """

    async def get_response(self, path: str, scope):
        if path == "order_attachments" or path.startswith("order_attachments/"):
            raise HTTPException(status_code=404)
        return await super().get_response(path, scope)

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Content-Security-Policy", "sandbox; default-src 'none'")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        return response


uploads_dir = Path("uploads")
uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", UploadStaticFiles(directory="uploads"), name="uploads")

app.include_router(auth_router)
app.include_router(budget_router)
app.include_router(dashboard_router)
app.include_router(orders_router)
app.include_router(order_status_router)
app.include_router(printers_router)
app.include_router(printer_queue_router)
app.include_router(products_router)
app.include_router(reports_router)
app.include_router(stock_router)
app.include_router(store_token_router)
