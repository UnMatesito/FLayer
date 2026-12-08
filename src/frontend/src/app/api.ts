import { normalizeApiError } from './error-normalizer';

const API_BASE = '/api';

export class ApiResponseError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

async function errorFromResponse(res: Response, fallback: string): Promise<ApiResponseError> {
  const detail = await res.json().catch(() => ({ status: res.status, statusText: res.statusText }));
  return new ApiResponseError(normalizeApiError(detail, fallback), res.status);
}

export interface FilamentSettings {
  recommended_nozzle_temp_min?: number | null;
  recommended_nozzle_temp_max?: number | null;
  flow_ratio?: number | null;
  nozzle_temperature?: number | null;
  max_volumetric_speed?: number | null;
  pressure_advance?: number | null;
  nominal_diameter?: number | null;
  plate_temperature?: number | null;
}

export interface Filament {
  id: string;
  user_id: string;
  color_name: string;
  color_hex: string;
  brand: string;
  filament_type: string;
  weight_grams: number;
  price_per_kg: number;
  min_stock_warning_grams: number;
  settings?: FilamentSettings | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface FilamentCreate {
  color_name: string;
  color_hex: string;
  brand?: string;
  filament_type: string;
  weight_grams?: number;
  price_per_kg?: number;
  min_stock_warning_grams?: number;
  settings?: FilamentSettings | null;
}

export interface FilamentUpdate {
  color_name?: string;
  color_hex?: string;
  brand?: string;
  filament_type?: string;
  price_per_kg?: number;
  min_stock_warning_grams?: number;
  settings?: FilamentSettings | null;
  is_active?: boolean;
}

export interface FilamentAdjust {
  delta_grams: number;
  notes?: string;
}

export interface FilamentAdjustResponse {
  id: string;
  weight_grams: number;
  movement_id: string;
}

export interface Supply {
  id: string;
  user_id: string;
  name: string;
  quantity: number;
  unit: string;
  min_stock_warning: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface SupplyCreate {
  name: string;
  quantity?: number;
  unit: string;
  min_stock_warning?: number;
}

export interface SupplyUpdate {
  name?: string;
  quantity?: number;
  unit?: string;
  min_stock_warning?: number;
  is_active?: boolean;
}

export interface StockMovement {
  id: string;
  filament_id?: string | null;
  filament_color_name?: string | null;
  supply_id?: string | null;
  supply_name?: string | null;
  movement_type: 'consumption' | 'adjustment' | 'reversal';
  quantity_grams?: number | null;
  quantity?: number | null;
  unit?: string | null;
  order_id?: string | null;
  order_reference?: string | null;
  created_by_user_id: string;
  notes?: string | null;
  created_at: string;
}

export interface PaginatedStockMovements {
  items: StockMovement[];
  total: number;
  page: number;
  per_page: number;
}

export interface MovementItemOption {
  key: string;
  id: string;
  type: 'product' | 'filament' | 'supply';
  type_label: string;
  label: string;
}

export interface UnifiedMovement {
  id: string;
  source: 'product' | 'stock_movement';
  item_id: string;
  item_type: 'product' | 'filament' | 'supply';
  item_type_label: string;
  item_name: string;
  movement_type: string;
  quantity: number;
  unit: string;
  order_id: string | null;
  created_by_user_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface PaginatedUnifiedMovements {
  items: UnifiedMovement[];
  total: number;
  page: number;
  per_page: number;
}

export interface LowStockFilament {
  id: string;
  color_name: string;
  weight_grams: number;
  min_stock_warning_grams: number;
}

export interface LowStockSupply {
  id: string;
  name: string;
  quantity: number;
  unit: string;
  min_stock_warning: number;
}

export interface LowStockProduct {
  id: string;
  name: string;
  stock_quantity: number;
  threshold: number;
}

export interface LowStockItem {
  id: string;
  type: 'product' | 'filament' | 'supply';
  label: string;
  current_stock: number;
  threshold: number;
  unit: string;
  href: string;
}

export interface LowStockResponse {
  filaments: LowStockFilament[];
  supplies: LowStockSupply[];
  products: LowStockProduct[];
  items: LowStockItem[];
}

export interface FileInfo {
  filename: string;
  url: string;
}

export interface CustomerData {
  name: string;
  email: string;
  phone?: string;
}

export type WorkType = 'impresion_3d' | 'diseno_3d' | 'product';

export type OrderCategory = 'print' | 'product';

export type DeliveryType = 'Presencial acordado' | 'Delivery' | 'Lo paso a buscar';

export const DELIVERY_TYPE_OPTIONS: { value: DeliveryType; label: string }[] = [
  { value: 'Presencial acordado', label: 'Presencial acordado' },
  { value: 'Delivery', label: 'Delivery' },
  { value: 'Lo paso a buscar', label: 'Lo paso a buscar' },
];

export const REFERRAL_OPTIONS = [
  { value: 'instagram', label: 'Instagram' },
  { value: 'facebook', label: 'Facebook' },
  { value: 'google', label: 'Google' },
  { value: 'recommendation', label: 'Recomendación' },
  { value: 'walk_in', label: 'Pasé por el local' },
  { value: 'other', label: 'Otro' },
  { value: 'unknown', label: 'No recuerdo' },
] as const;
export type ReferralSource = (typeof REFERRAL_OPTIONS)[number]['value'];
export function referralLabel(source: string | null | undefined): string {
  return REFERRAL_OPTIONS.find((option) => option.value === source)?.label ?? 'Sin dato';
}

export interface LineItem {
  product_id: string;
  name: string;
  quantity: number;
  unit_price: number;
}

export interface OrderPayload {
  customer: CustomerData;
  work_type: WorkType;
  description: string;
  token?: string;
  files?: FileInfo[];
  line_items?: LineItem[];
  order_category: OrderCategory;
  needs_3d_printing: boolean;
  needs_3d_modelling: boolean;
  dimensions?: string | null;
  type_of_delivery: DeliveryType;
  model_link?: string | null;
  model_links?: string[];
  needed_by_date?: string | null;
  referral_source?: ReferralSource | null;
}

export interface InternalOrderPayload extends OrderPayload {
  skip_client_notification?: boolean;
  status?: string;
  fixed_product_id?: string;
  total?: number;
}

export interface Order {
  id: string;
  customer_id: string;
  customer_name?: string | null;
  work_type: string;
  description: string;
  files: { filename: string; url?: string; kind?: 'model' | 'reference_image'; size_bytes?: number; storage_key?: string }[] | null;
  status: string;
  client_notified: boolean;
  order_category: OrderCategory;
  needs_3d_printing: boolean;
  needs_3d_modelling: boolean;
  dimensions?: string | null;
  type_of_delivery: DeliveryType;
  model_link?: string | null;
  model_links?: string[];
  needed_by_date?: string | null;
  referral_source?: ReferralSource | null;
  delivery_embalaje?: number | null;
  delivery_precio_envio?: number | null;
  filament_id?: string | null;
  grams_estimated?: number | null;
  fixed_product_id?: string | null;
  line_items?: LineItem[] | null;
  total?: number | null;
  has_budget?: boolean;
  production_inputs_removed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export type Currency = 'ARS' | 'USD' | 'EUR' | 'BRL' | 'GBP' | 'MXN';

export const CURRENCY_OPTIONS: { value: Currency; label: string; symbol: string }[] = [
  { value: 'ARS', label: 'ARS ($)', symbol: '$' },
  { value: 'USD', label: 'USD (US$)', symbol: 'US$' },
  { value: 'EUR', label: 'EUR (€)', symbol: '€' },
  { value: 'BRL', label: 'BRL (R$)', symbol: 'R$' },
  { value: 'GBP', label: 'GBP (£)', symbol: '£' },
  { value: 'MXN', label: 'MXN (MX$)', symbol: 'MX$' },
];

export function currencySymbol(currency: Currency): string {
  return CURRENCY_OPTIONS.find((c) => c.value === currency)?.symbol ?? '$';
}

export const MACHINE_DEFAULT_FALLBACKS: Record<Currency, { lifespan_hours: number; spare_parts_cost: number }> = {
  ARS: { lifespan_hours: 4320, spare_parts_cost: 150000 },
  USD: { lifespan_hours: 5000, spare_parts_cost: 400 },
  EUR: { lifespan_hours: 5000, spare_parts_cost: 400 },
  BRL: { lifespan_hours: 5000, spare_parts_cost: 2200 },
  GBP: { lifespan_hours: 5000, spare_parts_cost: 320 },
  MXN: { lifespan_hours: 5000, spare_parts_cost: 8000 },
};

export const FILAMENT_DEFAULT_PRICE_PER_KG: Record<Currency, number> = {
  ARS: 19000,
  USD: 25,
  EUR: 25,
  BRL: 130,
  GBP: 20,
  MXN: 450,
};

export interface User {
  id: string;
  email: string;
  name: string;
  business_name: string | null;
  primary_color: string | null;
  logo_url: string | null;
  favicon_url: string | null;
  currency: Currency;
}

export interface ProfileUpdate {
  name?: string;
  business_name?: string | null;
  primary_color?: string | null;
  currency?: Currency;
}

export interface LoginResponse {
  user: User;
  otp_required: boolean;
}

export interface RegisterPayload {
  email: string;
  name: string;
  business_name?: string | null;
  password: string;
  currency: Currency;
  primary_color?: string | null;
}

export interface RegisterResponse {
  user: User;
  otp_required: boolean;
}

export async function updateProfile(payload: ProfileUpdate): Promise<User> {
  const res = await fetch(`${API_BASE}/auth/me`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo guardar el perfil');
  }
  return res.json();
}

export async function uploadLogo(file: File): Promise<User> {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${API_BASE}/auth/me/logo`, {
    method: 'POST',
    body: formData,
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo subir el logo');
  }
  return res.json();
}

export async function removeLogo(): Promise<User> {
  const res = await fetch(`${API_BASE}/auth/me/logo`, {
    method: 'DELETE',
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo quitar el logo');
  }
  return res.json();
}

export async function uploadFavicon(file: File): Promise<User> {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${API_BASE}/auth/me/favicon`, {
    method: 'POST',
    body: formData,
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo subir el favicon');
  }
  return res.json();
}

export async function removeFavicon(): Promise<User> {
  const res = await fetch(`${API_BASE}/auth/me/favicon`, {
    method: 'DELETE',
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo quitar el favicon');
  }
  return res.json();
}

export interface BudgetParameters {
  currency: Currency;
  electricity_price_kwh: number;
  error_margin_percent: number;
  is_default: boolean;
}

export interface BudgetParametersBundle {
  parameters: Record<Currency, BudgetParameters>;
}

export interface BudgetParametersUpdate {
  electricity_price_kwh: number;
  error_margin_percent: number;
}

export async function fetchBudgetParameters(): Promise<BudgetParametersBundle> {
  const res = await fetch(`${API_BASE}/budget-parameters`, { credentials: 'include' });
  return handleResponse<BudgetParametersBundle>(res);
}

export async function updateBudgetParameters(
  currency: Currency,
  payload: BudgetParametersUpdate,
): Promise<BudgetParameters> {
  const res = await fetch(`${API_BASE}/budget-parameters/${currency}`, {
    method: 'PUT',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse<BudgetParameters>(res);
}

export async function updateUserCurrency(currency: Currency): Promise<User> {
  return updateProfile({ currency });
}

// Dashboard summary
export interface DashboardKpis {
  orders_month: number;
  revenue_month: number;
  pending_orders: number;
  printing_orders: number;
  budgeted_value_quoting: number;
  low_stock_filaments: number;
  low_stock_supplies: number;
  low_stock_products: number;
  printers_active: number;
  maintenance_month: number;
}

export interface ActivityPoint {
  date: string;
  orders: number;
  revenue: number;
}

export interface RecentOrderItem {
  id: string;
  short_id: string;
  customer_name: string;
  work_type: string;
  status: string;
  final_value: number;
  created_at: string;
}

export interface PrinterBayItem {
  id: string;
  name: string;
  brand: string | null;
  model: string | null;
  maintenance_month: number;
}

export interface DashboardSummary {
  as_of: string;
  kpis: DashboardKpis;
  activity: ActivityPoint[];
  recent_orders: RecentOrderItem[];
  low_stock: LowStockResponse;
  printers: PrinterBayItem[];
}

export async function fetchDashboardSummary(): Promise<DashboardSummary> {
  const res = await fetch(`${API_BASE}/dashboard/summary`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar la vista general');
  return res.json();
}

// Reports
export type ReportsGranularity = 'day' | 'month';

export interface ReportsRangeParams {
  date_from: string;
  date_to: string;
  granularity: ReportsGranularity;
}

export interface ReportsKpis {
  orders: number;
  revenue: number;
  average_ticket: number;
  cancelled_orders: number;
  cancellation_rate: number;
}

export interface ReportsSeriesPoint {
  date: string;
  orders: number;
  revenue: number;
}

export interface ReportsCategoryBreakdown {
  category: 'print' | 'product';
  orders: number;
  revenue: number;
}

export interface ReportsStatusBreakdown {
  status: string;
  orders: number;
  revenue: number;
}

export interface ReportsProduction {
  delivered_orders: number;
  average_cycle_days: number;
}

export interface ReportsTopCustomer {
  customer_id: string;
  customer_name: string;
  orders: number;
  revenue: number;
}

export interface ReportsTopProduct {
  product_id: string | null;
  name: string;
  quantity: number;
  revenue: number;
}

export interface ReportsFilamentConsumption {
  filament_type: string;
  brand: string;
  color_name?: string | null;
  color_hex?: string | null;
  grams: number;
  movements: number;
}

export interface ReportsMaterials {
  total_grams: number;
  by_filament: ReportsFilamentConsumption[];
}

export interface FinancialWindow {
  revenue: number;
  cost: number;
  gross_profit: number;
  margin_pct: number;
  average_ticket: number;
  cohort_orders: number;
  delivered_orders: number;
  unbudgeted_delivered: number;
}

export interface FinancialGrowth {
  gross_profit_pct: number | null;
  average_ticket_pct: number | null;
  delivered_orders_pct: number | null;
}

export interface FinancialReport {
  current: FinancialWindow;
  previous: FinancialWindow;
  growth: FinancialGrowth;
  previous_range: { date_from: string; date_to: string };
}

export interface ReportsOverview {
  as_of: string;
  range: {
    date_from: string;
    date_to: string;
    granularity: ReportsGranularity;
    currency: Currency;
  };
  kpis: ReportsKpis;
  series: ReportsSeriesPoint[];
  by_category: ReportsCategoryBreakdown[];
  by_status: ReportsStatusBreakdown[];
  referral_sources?: { source: string; label: string; orders: number; share_pct: number }[];
  production: ReportsProduction;
  financial: FinancialReport;
  top_customers: ReportsTopCustomer[];
  top_products: ReportsTopProduct[];
  materials: ReportsMaterials;
}

function reportsQuery(params: ReportsRangeParams): string {
  const qs = new URLSearchParams({
    date_from: params.date_from,
    date_to: params.date_to,
    granularity: params.granularity,
  });
  return qs.toString();
}

export async function fetchReportsOverview(
  params: ReportsRangeParams,
): Promise<ReportsOverview> {
  const res = await fetch(`${API_BASE}/reports/overview?${reportsQuery(params)}`, {
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar el reporte');
  return res.json();
}

export async function downloadReportsCsv(
  params: ReportsRangeParams,
): Promise<{ blob: Blob; filename: string }> {
  const res = await fetch(`${API_BASE}/reports/export?${reportsQuery(params)}`, {
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo exportar el reporte');

  const disposition = res.headers.get('Content-Disposition') ?? '';
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  const filename =
    match?.[1] ??
    `reporte_${params.date_from}_${params.date_to}_${params.granularity}.csv`;

  return { blob: await res.blob(), filename };
}

export async function login(email: string, password: string): Promise<LoginResponse> {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo iniciar sesión');
  }
  return res.json();
}

export async function registerUser(payload: RegisterPayload): Promise<RegisterResponse> {
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo crear la cuenta');
  }
  return res.json();
}

export async function verifyOtp(code: string): Promise<void> {
  const res = await fetch(`${API_BASE}/auth/otp/verify`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code }),
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo verificar el código');
  }
}

export async function sendOtp(): Promise<void> {
  const res = await fetch(`${API_BASE}/auth/otp/send`, {
    method: 'POST',
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo enviar el código');
  }
}

export async function fetchMe(): Promise<User> {
  const res = await fetch(`${API_BASE}/auth/me`, {
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error('Not authenticated');
  }
  return res.json();
}

export async function logout(): Promise<void> {
  await fetch(`${API_BASE}/auth/logout`, {
    method: 'POST',
    credentials: 'include',
  });
}

export async function createPublicOrder(
  payload: OrderPayload
): Promise<Order> {
  const res = await fetch(`${API_BASE}/public/orders`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo crear el pedido');
  }
  return res.json();
}

export async function createPublicOrderWithAttachments(
  payload: OrderPayload,
  modelFiles: File[],
  referenceImages: File[],
): Promise<Order> {
  const form = new FormData();
  form.append('order', JSON.stringify(payload));
  modelFiles.forEach((file) => form.append('model_files', file));
  referenceImages.forEach((file) => form.append('reference_images', file));
  const res = await fetch(`${API_BASE}/public/orders/with-attachments`, {
    method: 'POST', body: form,
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo crear el pedido');
  return res.json();
}

export async function downloadOrderAttachment(orderId: string, index: number): Promise<Blob> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/attachments/${index}`, {
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo descargar el archivo');
  return res.blob();
}

export async function createInternalOrder(
  payload: InternalOrderPayload,
): Promise<Order> {
  const res = await fetch(`${API_BASE}/orders`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo crear el pedido');
  }
  return res.json();
}

export async function fetchAllOrders(): Promise<Order[]> {
  const res = await fetch(`${API_BASE}/orders`, {
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudieron cargar los pedidos');
  }
  return res.json();
}

export interface OrderPaymentSummary {
  paid_amount: number;
  currency: Currency;
  total_amount: number | null;
  payment_percentage: number | null;
  outstanding_amount: number | null;
  overpaid_amount: number | null;
  is_paid_in_full: boolean;
}

export interface OrderDetail extends Order, OrderPaymentSummary {
  customer_name: string;
  customer_email: string;
  quote_notes: string | null;
  payment_agreement: string | null;
}

export interface StatusChangeResponse {
  id: string;
  status: string;
}

export interface OrderStatus {
  id: string;
  name: string;
}

export async function fetchOrderDetail(orderId: string): Promise<OrderDetail> {
  const res = await fetch(`${API_BASE}/orders/${orderId}`, {
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo cargar el pedido');
  }
  return res.json();
}

export async function updateQuoteNotes(orderId: string, quoteNotes: string | null): Promise<OrderDetail> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/quote-notes`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ quote_notes: quoteNotes }), credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudieron guardar las notas');
  return res.json();
}

export async function updatePaymentAgreement(orderId: string, paymentAgreement: string | null): Promise<OrderDetail> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/payment-agreement`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ payment_agreement: paymentAgreement }), credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudieron guardar las condiciones de pago');
  return res.json();
}

export async function downloadBudgetPdf(orderId: string): Promise<{ blob: Blob; filename: string }> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/budget/export`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo exportar el presupuesto');
  const disposition = res.headers.get('Content-Disposition') ?? '';
  const filename = /filename="?([^";]+)"?/i.exec(disposition)?.[1] ?? `Presupuesto_${orderId}.pdf`;
  return { blob: await res.blob(), filename };
}

export async function updateOrderPayment(
  orderId: string,
  payload: Pick<OrderPaymentSummary, 'paid_amount' | 'currency'>,
): Promise<OrderPaymentSummary & { id: string }> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/payment`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo guardar el pago');
  return res.json();
}

export async function updateOrderStatus(
  orderId: string,
  status: string,
  filamentId?: string,
  grams?: number,
  printerId?: string,
): Promise<StatusChangeResponse> {
  const body: Record<string, unknown> = { status };
  if (filamentId !== undefined) body.filament_id = filamentId;
  if (grams !== undefined) body.grams = grams;
  if (printerId !== undefined) body.printer_id = printerId;
  const res = await fetch(`${API_BASE}/orders/${orderId}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo cambiar el estado');
  }
  return res.json();
}

export interface DeliveryCostPayload {
  embalaje: number;
  precio_envio: number;
}

export async function updateDeliveryCost(
  orderId: string,
  payload: DeliveryCostPayload,
): Promise<Order> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/delivery-cost`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo guardar el costo de entrega');
  }
  return res.json();
}

export async function fetchFilaments(includeInactive = false): Promise<Filament[]> {
  const res = await fetch(`${API_BASE}/filaments?include_inactive=${includeInactive}`, {
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudieron cargar los filamentos');
  return res.json();
}

export async function createFilament(payload: FilamentCreate): Promise<Filament> {
  const res = await fetch(`${API_BASE}/filaments`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo crear el filamento');
  return res.json();
}

export async function fetchFilament(id: string): Promise<Filament> {
  const res = await fetch(`${API_BASE}/filaments/${id}`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar el filamento');
  return res.json();
}

export async function updateFilament(id: string, payload: FilamentUpdate): Promise<Filament> {
  const res = await fetch(`${API_BASE}/filaments/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo actualizar el filamento');
  return res.json();
}

export async function adjustFilamentWeight(id: string, payload: FilamentAdjust): Promise<FilamentAdjustResponse> {
  const res = await fetch(`${API_BASE}/filaments/${id}/adjust`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo ajustar el peso');
  return res.json();
}

export async function fetchSupplies(includeInactive = false): Promise<Supply[]> {
  const res = await fetch(`${API_BASE}/supplies?include_inactive=${includeInactive}`, {
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudieron cargar los insumos');
  return res.json();
}

export async function createSupply(payload: SupplyCreate): Promise<Supply> {
  const res = await fetch(`${API_BASE}/supplies`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo crear el insumo');
  return res.json();
}

export async function updateSupply(id: string, payload: SupplyUpdate): Promise<Supply> {
  const res = await fetch(`${API_BASE}/supplies/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo actualizar el insumo');
  return res.json();
}

export interface SupplyAdjust {
  delta: number;
  notes?: string;
}

export interface SupplyAdjustResult {
  id: string;
  quantity: number;
  movement_id: string;
}

export async function adjustSupply(id: string, payload: SupplyAdjust): Promise<SupplyAdjustResult> {
  const res = await fetch(`${API_BASE}/supplies/${id}/adjust`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo ajustar el insumo');
  return res.json();
}

export async function fetchStockMovements(params?: {
  filament_id?: string;
  supply_id?: string;
  movement_type?: string;
  order_id?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  per_page?: number;
}): Promise<PaginatedStockMovements> {
  const qs = new URLSearchParams();
  if (params) {
    Object.entries(params).forEach(([k, v]) => { if (v !== undefined) qs.set(k, String(v)); });
  }
  const res = await fetch(`${API_BASE}/stock-movements?${qs}`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar el historial');
  return res.json();
}

export async function fetchMovementItems(q?: string): Promise<MovementItemOption[]> {
  const qs = q ? `?q=${encodeURIComponent(q)}` : '';
  const res = await fetch(`${API_BASE}/stock/movement-items${qs}`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudieron cargar los elementos del historial');
  return res.json();
}

export async function fetchUnifiedMovements(params?: {
  item_keys?: string[];
  movement_type?: string;
  order_id?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  per_page?: number;
}): Promise<PaginatedUnifiedMovements> {
  const qs = new URLSearchParams();
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (Array.isArray(v)) v.forEach((item) => qs.append(k, item));
      else if (v !== undefined) qs.set(k, String(v));
    });
  }
  const res = await fetch(`${API_BASE}/stock/movements/unified?${qs}`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar el historial');
  return res.json();
}

export async function fetchLowStock(): Promise<LowStockResponse> {
  const res = await fetch(`${API_BASE}/stock/low-stock`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar el stock bajo');
  return res.json();
}

export async function fetchOrderStatuses(): Promise<OrderStatus[]> {
  const res = await fetch(`${API_BASE}/order-statuses`, {
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudieron cargar los estados');
  }
  return res.json();
}

// Product types
export interface Product {
  id: string;
  user_id: string;
  name: string;
  description: string | null;
  price: number;
  stock_quantity: number;
  image_url: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProductCreate {
  name: string;
  price: number;
  description?: string | null;
  stock_quantity?: number;
}

export interface ProductUpdate {
  name?: string;
  price?: number;
  description?: string | null;
  stock_quantity?: number;
  is_active?: boolean;
}

export interface ProductStockMovement {
  id: string;
  product_id: string;
  movement_type: string;
  quantity: number;
  order_id: string | null;
  notes: string | null;
  created_at: string;
}

export interface ProductStockAdjust {
  delta_quantity: number;
  notes?: string | null;
}

export interface ProductStockAdjustResponse {
  id: string;
  stock_quantity: number;
  movement_id: string;
}

export async function fetchProducts(showInactive = false): Promise<Product[]> {
  const res = await fetch(`${API_BASE}/products?show_inactive=${showInactive}`, {
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudieron cargar los productos');
  return res.json();
}

export async function fetchProduct(id: string): Promise<Product> {
  const res = await fetch(`${API_BASE}/products/${id}`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar el producto');
  return res.json();
}

export async function createProduct(payload: ProductCreate): Promise<Product> {
  const res = await fetch(`${API_BASE}/products`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo crear el producto');
  return res.json();
}

export async function updateProduct(id: string, payload: ProductUpdate): Promise<Product> {
  const res = await fetch(`${API_BASE}/products/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo actualizar el producto');
  return res.json();
}

export async function uploadProductImage(id: string, file: File): Promise<Product> {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${API_BASE}/products/${id}/image`, {
    method: 'POST',
    body: formData,
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo subir la imagen');
  return res.json();
}

export async function fetchProductStockMovements(id: string): Promise<ProductStockMovement[]> {
  const res = await fetch(`${API_BASE}/products/${id}/stock-movements`, {
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudieron cargar los movimientos de stock');
  return res.json();
}

export async function adjustProductStock(id: string, payload: ProductStockAdjust): Promise<ProductStockAdjustResponse> {
  const res = await fetch(`${API_BASE}/products/${id}/adjust`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo ajustar el stock');
  return res.json();
}

export async function deleteProduct(id: string): Promise<Product> {
  const res = await fetch(`${API_BASE}/products/${id}`, {
    method: 'DELETE',
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo archivar el producto');
  return res.json();
}

// Budget types
export interface FilamentItemInput {
  product_id?: string | null;
  product_name?: string | null;
  grams: number;
}

export interface FilamentItemResponse {
  product_id: string | null;
  product_name: string;
  sku: string;
  grams: number;
  price_per_kg: number;
  cost: number;
}

export type BudgetMarginType =
  | 'high_volume'
  | 'medium_volume'
  | 'wholesale'
  | 'intermediate'
  | 'retail'
  | 'keychain'
  | 'custom';

export const BUDGET_MARGIN_OPTIONS: Array<{
  value: BudgetMarginType;
  multiplier: number;
  label: string;
  reference: string;
}> = [
  { value: 'high_volume', multiplier: 2.0, label: '×2.0', reference: 'Alto volumen / descuento' },
  { value: 'medium_volume', multiplier: 2.5, label: '×2.5', reference: 'Volumen medio' },
  { value: 'wholesale', multiplier: 3.0, label: '×3.0', reference: 'Mayorista' },
  { value: 'intermediate', multiplier: 3.5, label: '×3.5', reference: 'Intermedio' },
  { value: 'retail', multiplier: 4.0, label: '×4.0', reference: 'Minorista' },
  { value: 'keychain', multiplier: 5.0, label: '×5.0', reference: 'Llaveros / piezas chicas' },
];

export interface BudgetCreate {
  currency: Currency | null;
  printer_id?: string | null;
  filament_items: FilamentItemInput[];
  manual_filament_cost?: number | null;
  manual_grams?: number | null;
  hours: number;
  minutes: number;
  margin_type: BudgetMarginType;
  margin_multiplier?: number | null;
  extra_costs?: number;
  assembly_cost?: number;
  sanding_cost?: number;
  painting_cost?: number;
  manual_price?: number | null;
  notes?: string;
}

export interface BudgetUpdate {
  currency?: Currency;
  printer_id?: string | null;
  filament_items?: FilamentItemInput[];
  manual_filament_cost?: number | null;
  manual_grams?: number | null;
  hours?: number;
  minutes?: number;
  margin_type?: BudgetMarginType;
  margin_multiplier?: number | null;
  extra_costs?: number;
  assembly_cost?: number;
  sanding_cost?: number;
  painting_cost?: number;
  manual_price?: number | null;
  notes?: string;
}

export interface BudgetResponse {
  id: string;
  order_id: string;
  version: number;
  currency: Currency;
  printer_id: string | null;
  printer_name: string | null;
  power_watts: number | null;
  lifespan_hours: number | null;
  spare_parts_cost: number | null;
  filament_items: FilamentItemResponse[];
  manual_filament_cost: number | null;
  manual_grams: number | null;
  hours: number;
  minutes: number;
  margin_type: BudgetMarginType;
  extra_costs: number;
  assembly_cost: number;
  sanding_cost: number;
  painting_cost: number;
  error_margin_percent: number;
  margin_multiplier: number;
  final_price: number;
  manual_price: number | null;
  filament_total: number;
  electricity_cost: number;
  amortization_cost: number;
  subtotal: number;
  subtotal_with_error: number;
  post_processing_total: number;
  total_before_margin: number;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo completar la operación');
  }
  return res.json();
}

export async function fetchBudget(orderId: string): Promise<BudgetResponse> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/budget`, { credentials: 'include' });
  return handleResponse<BudgetResponse>(res);
}

export async function createBudget(orderId: string, data: BudgetCreate): Promise<BudgetResponse> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/budget`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return handleResponse<BudgetResponse>(res);
}

export async function updateBudget(orderId: string, data: BudgetUpdate): Promise<BudgetResponse> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/budget`, {
    method: 'PUT',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return handleResponse<BudgetResponse>(res);
}

export async function previewBudget(orderId: string, data: BudgetCreate): Promise<BudgetResponse> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/budget/preview`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  return handleResponse<BudgetResponse>(res);
}

export async function fetchPublicProducts(token?: string): Promise<Product[]> {
  const params = token ? `?token=${encodeURIComponent(token)}` : '';
  const res = await fetch(`${API_BASE}/public/products${params}`);
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudieron cargar los productos');
  }
  return res.json();
}

export async function fetchStoreToken(): Promise<{ token: string; url: string }> {
  const res = await fetch(`${API_BASE}/store-token`, { credentials: 'include' });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo cargar el link de tienda');
  }
  return res.json();
}

export async function createStoreToken(): Promise<{ token: string; url: string }> {
  const res = await fetch(`${API_BASE}/store-token`, {
    method: 'POST',
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo crear el enlace del formulario');
  }
  return res.json();
}

export async function regenerateStoreToken(): Promise<{ token: string; url: string }> {
  const res = await fetch(`${API_BASE}/store-token/regenerate`, {
    method: 'POST',
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo regenerar el link de tienda');
  }
  return res.json();
}

// Printer types
export interface Printer {
  id: string;
  user_id: string;
  name: string;
  brand: string | null;
  model: string | null;
  nozzle_sizes: string[];
  power_watts: number | null;
  lifespan_hours: number | null;
  spare_parts_cost: number | null;
  image_url: string | null;
  notes: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface PrinterCreate {
  name: string;
  brand?: string | null;
  model?: string | null;
  nozzle_sizes?: string[];
  power_watts?: number | null;
  lifespan_hours?: number | null;
  spare_parts_cost?: number | null;
  image_url?: string | null;
  notes?: string | null;
}

export interface PrinterUpdate {
  name?: string;
  brand?: string | null;
  model?: string | null;
  nozzle_sizes?: string[];
  power_watts?: number | null;
  lifespan_hours?: number | null;
  spare_parts_cost?: number | null;
  image_url?: string | null;
  notes?: string | null;
}

export type MaintenanceType = 'calibration' | 'cleaning' | 'repair';

export interface MaintenanceRecord {
  id: string;
  printer_id: string;
  maintenance_type: MaintenanceType;
  maintenance_date: string;
  description: string;
  cost: number | null;
  created_at: string;
}

export interface MaintenanceCreate {
  maintenance_type: MaintenanceType;
  maintenance_date: string;
  description: string;
  cost?: number | null;
}

export interface PrinterCatalogBrand {
  brand: string;
  models: string[];
}

export interface PrinterCatalog {
  brands: PrinterCatalogBrand[];
}

export async function fetchPrinters(): Promise<Printer[]> {
  const res = await fetch(`${API_BASE}/printers`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudieron cargar las impresoras');
  return res.json();
}

export async function fetchPrinter(id: string): Promise<Printer> {
  const res = await fetch(`${API_BASE}/printers/${id}`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar la impresora');
  return res.json();
}

export async function createPrinter(payload: PrinterCreate): Promise<Printer> {
  const res = await fetch(`${API_BASE}/printers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo crear la impresora');
  return res.json();
}

export async function updatePrinter(id: string, payload: PrinterUpdate): Promise<Printer> {
  const res = await fetch(`${API_BASE}/printers/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo actualizar la impresora');
  return res.json();
}

export async function deletePrinter(id: string): Promise<{ id: string; is_active: boolean }> {
  const res = await fetch(`${API_BASE}/printers/${id}`, {
    method: 'DELETE',
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo archivar la impresora');
  return res.json();
}

export async function fetchPrinterMaintenance(id: string): Promise<MaintenanceRecord[]> {
  const res = await fetch(`${API_BASE}/printers/${id}/maintenance`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar el mantenimiento');
  return res.json();
}

export async function createPrinterMaintenance(id: string, payload: MaintenanceCreate): Promise<MaintenanceRecord> {
  const res = await fetch(`${API_BASE}/printers/${id}/maintenance`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    credentials: 'include',
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo crear el mantenimiento');
  return res.json();
}

export async function fetchPrinterCatalog(): Promise<PrinterCatalog> {
  const res = await fetch(`${API_BASE}/printers/catalog`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar el catálogo de impresoras');
  return res.json();
}

export interface QueuePrinter {
  id: string;
  name: string;
  image_url: string | null;
}

export interface PrinterQueueItem {
  id: string;
  printer_id: string;
  source: 'order' | 'manual';
  order_id: string | null;
  title: string;
  customer_name: string | null;
  order_description: string | null;
  notes: string | null;
  status: 'queued' | 'done' | 'cancelled';
  created_at: string;
  updated_at: string;
}

export interface PrinterQueue {
  printer: QueuePrinter;
  items: PrinterQueueItem[];
}

export interface PrinterQueueBoard {
  printers: PrinterQueue[];
}

export interface QueueEligibleOrder {
  id: string;
  short_id: string;
  customer_name: string;
  description: string;
  updated_at: string;
}

export interface QueueItemCreate {
  printer_id: string;
  order_id?: string;
  title?: string;
  notes?: string;
}

export async function fetchPrinterQueue(): Promise<PrinterQueueBoard> {
  const res = await fetch(`${API_BASE}/printer-queue`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo cargar la cola');
  return res.json();
}

export async function fetchQueueEligibleOrders(): Promise<QueueEligibleOrder[]> {
  const res = await fetch(`${API_BASE}/printer-queue/eligible-orders`, { credentials: 'include' });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudieron cargar los pedidos imprimibles');
  return res.json();
}

export async function createQueueItem(payload: QueueItemCreate): Promise<PrinterQueueItem> {
  const res = await fetch(`${API_BASE}/printer-queue/items`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo agregar a la cola');
  return res.json();
}

export async function moveQueueItem(itemId: string, printerId: string): Promise<PrinterQueueItem> {
  const res = await fetch(`${API_BASE}/printer-queue/items/${itemId}/move`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ printer_id: printerId }),
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo mover el trabajo');
  return res.json();
}

export async function updateQueueItemStatus(
  itemId: string,
  status: 'done' | 'cancelled',
): Promise<PrinterQueueItem> {
  const res = await fetch(`${API_BASE}/printer-queue/items/${itemId}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ status }),
  });
  if (!res.ok) throw await errorFromResponse(res, 'No se pudo actualizar la cola');
  return res.json();
}

// Order Status History types
export interface OrderStatusHistoryEntry {
  id: string;
  order_id: string;
  from_status: string;
  to_status: string;
  changed_by_user_id: string;
  changed_by_name: string;
  created_at: string;
}

export async function fetchOrderStatusHistory(orderId: string): Promise<OrderStatusHistoryEntry[]> {
  const res = await fetch(`${API_BASE}/orders/${orderId}/history`, {
    credentials: 'include',
  });
  if (!res.ok) {
    throw await errorFromResponse(res, 'No se pudo cargar el historial de estados');
  }
  return res.json();
}
