import csv
import io
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import get_current_user
from backend.database import get_db
from backend.models.user import User
from backend.schemas.reports import (
    CategoryBreakdown,
    FilamentConsumption,
    FinancialGrowth,
    FinancialPreviousRange,
    FinancialReport,
    FinancialWindow,
    MaterialsReport,
    ProductionReport,
    ReportKpis,
    ReportRange,
    ReportsOverviewResponse,
    ReportSeriesPoint,
    ReferralBreakdown,
    StatusBreakdown,
    TopCustomer,
    TopProduct,
)
from backend.services.reports_service import reports_service

router = APIRouter()

INVALID_RANGE_DETAIL = "La fecha inicial no puede ser posterior a la fecha final."


def _validate_range(date_from: date, date_to: date) -> None:
    if date_from > date_to:
        raise HTTPException(status_code=422, detail=INVALID_RANGE_DETAIL)


@router.get("/api/reports/overview", response_model=ReportsOverviewResponse)
async def get_reports_overview(
    date_from: date = Query(...),
    date_to: date = Query(...),
    granularity: Literal["day", "month"] = Query("day"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReportsOverviewResponse:
    _validate_range(date_from, date_to)
    data = await reports_service.build_overview(
        db, current_user.id, date_from, date_to, granularity
    )
    data["range"]["currency"] = current_user.currency

    financial = data["financial"]
    return ReportsOverviewResponse(
        as_of=datetime.now(timezone.utc),
        range=ReportRange(**data["range"]),
        kpis=ReportKpis(**data["kpis"]),
        series=[ReportSeriesPoint(**point) for point in data["series"]],
        by_category=[CategoryBreakdown(**item) for item in data["by_category"]],
        by_status=[StatusBreakdown(**item) for item in data["by_status"]],
        referral_sources=[ReferralBreakdown(**item) for item in data["referral_sources"]],
        production=ProductionReport(**data["production"]),
        financial=FinancialReport(
            current=FinancialWindow(**financial["current"]),
            previous=FinancialWindow(**financial["previous"]),
            growth=FinancialGrowth(**financial["growth"]),
            previous_range=FinancialPreviousRange(**financial["previous_range"]),
        ),
        top_customers=[TopCustomer(**item) for item in data["top_customers"]],
        top_products=[TopProduct(**item) for item in data["top_products"]],
        materials=MaterialsReport(
            total_grams=data["materials"]["total_grams"],
            by_filament=[
                FilamentConsumption(**item)
                for item in data["materials"]["by_filament"]
            ],
        ),
    )


@router.get("/api/reports/export")
async def export_reports_csv(
    date_from: date = Query(...),
    date_to: date = Query(...),
    granularity: Literal["day", "month"] = Query("day"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    _validate_range(date_from, date_to)
    series = await reports_service.build_series(
        db, current_user.id, date_from, date_to, granularity
    )

    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["date", "orders", "revenue"])
    for point in series:
        writer.writerow(
            [point["date"], point["orders"], f'{point["revenue"]:.2f}']
        )

    body = "\ufeff" + output.getvalue()
    filename = f"reporte_{date_from.isoformat()}_{date_to.isoformat()}_{granularity}.csv"
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
