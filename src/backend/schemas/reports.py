from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel


class ReportRange(BaseModel):
    date_from: date
    date_to: date
    granularity: str
    currency: str


class ReportKpis(BaseModel):
    orders: int
    revenue: float
    average_ticket: float
    cancelled_orders: int
    cancellation_rate: float


class ReportSeriesPoint(BaseModel):
    date: str
    orders: int
    revenue: float


class CategoryBreakdown(BaseModel):
    category: str
    orders: int
    revenue: float


class StatusBreakdown(BaseModel):
    status: str
    orders: int
    revenue: float


class ReferralBreakdown(BaseModel):
    source: str
    label: str
    orders: int
    share_pct: float


class ProductionReport(BaseModel):
    delivered_orders: int
    average_cycle_days: float


class TopCustomer(BaseModel):
    customer_id: UUID
    customer_name: str
    orders: int
    revenue: float


class TopProduct(BaseModel):
    product_id: str | None = None
    name: str
    quantity: int
    revenue: float


class FilamentConsumption(BaseModel):
    filament_type: str
    brand: str
    color_name: str | None = None
    color_hex: str | None = None
    grams: float
    movements: int


class MaterialsReport(BaseModel):
    total_grams: float
    by_filament: list[FilamentConsumption]


class FinancialWindow(BaseModel):
    revenue: float
    cost: float
    gross_profit: float
    margin_pct: float
    average_ticket: float
    cohort_orders: int
    delivered_orders: int
    unbudgeted_delivered: int


class FinancialGrowth(BaseModel):
    gross_profit_pct: float | None = None
    average_ticket_pct: float | None = None
    delivered_orders_pct: float | None = None


class FinancialPreviousRange(BaseModel):
    date_from: date | str
    date_to: date | str


class FinancialReport(BaseModel):
    current: FinancialWindow
    previous: FinancialWindow
    growth: FinancialGrowth
    previous_range: FinancialPreviousRange


class ReportsOverviewResponse(BaseModel):
    as_of: datetime
    range: ReportRange
    kpis: ReportKpis
    series: list[ReportSeriesPoint]
    by_category: list[CategoryBreakdown]
    by_status: list[StatusBreakdown]
    referral_sources: list[ReferralBreakdown]
    production: ProductionReport
    financial: FinancialReport
    top_customers: list[TopCustomer]
    top_products: list[TopProduct]
    materials: MaterialsReport
