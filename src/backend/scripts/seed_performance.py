from __future__ import annotations

import argparse
import asyncio
import random
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any

import bcrypt
from faker import Faker
from sqlalchemy import delete, select

from backend.database import get_async_session, get_engine
from backend.models import (
    Budget,
    BudgetParameters,
    Customer,
    Filament,
    FixedProduct,
    Order,
    OrderNote,
    OrderStatus,
    OrderStatusHistory,
    OrderStatuses,
    Printer,
    PrinterMaintenance,
    PrinterQueueItem,
    ProductStockMovement,
    StockMovement,
    StoreToken,
    Supply,
    User,
)
from backend.schemas.auth import ALL_CURRENCIES
from backend.services.budget_service import (
    calculate_breakdown,
    get_budget_parameters,
    resolve_machine_params,
)

ENGINE = get_engine()
ASYNC_SESSION = get_async_session()

TEST_EMAIL = "test@flayer.com"
TEST_PASSWORD = "test123"
CURRENCY = "ARS"
STAGES = [
    OrderStatuses.NEW,
    OrderStatuses.QUOTING,
    OrderStatuses.PRINTING,
    OrderStatuses.READY,
    OrderStatuses.DELIVERED,
]
MARGIN_TYPES = ["high_volume", "medium_volume", "wholesale", "intermediate", "retail", "keychain"]

COLORS = [
    ("Negro", "#111111"),
    ("Blanco", "#FFFFFF"),
    ("Gris", "#6B7280"),
    ("Rojo", "#D32F2F"),
    ("Azul", "#1D4ED8"),
    ("Celeste", "#38BDF8"),
    ("Verde", "#15803D"),
    ("Amarillo", "#FACC15"),
    ("Naranja", "#F97316"),
    ("Violeta", "#7C3AED"),
    ("Rosa", "#EC4899"),
    ("Cobre", "#B87333"),
    ("Dorado", "#D4AF37"),
    ("Plateado", "#C0C0C0"),
    ("Turquesa", "#14B8A6"),
    ("Fucsia", "#C026D3"),
    ("Beige", "#D6C7A1"),
    ("Marron", "#7C4A03"),
]

BRANDS = [
    "Bambu Lab",
    "Creality",
    "Prusa",
    "Sunlu",
    "eSun",
    "Grilon3",
    "Hellbot",
    "Devil Design",
    "Polymaker",
    "Overture",
    "Elegoo",
    "Anycubic",
]

FILAMENT_TYPES: dict[str, dict[str, Any]] = {
    "PLA": {"nozzle": (190, 220), "plate": 60},
    "PLA+": {"nozzle": (200, 230), "plate": 60},
    "Silk PLA": {"nozzle": (200, 230), "plate": 60},
    "PETG": {"nozzle": (230, 250), "plate": 80},
    "ABS": {"nozzle": (240, 260), "plate": 100},
    "ASA": {"nozzle": (240, 260), "plate": 100},
    "TPU": {"nozzle": (210, 230), "plate": 50},
}

PRODUCT_TEMPLATES = [
    ("Llavero", 2200, "Llavero impreso en PLA con terminación mate."),
    ("Maceta", 6200, "Maceta decorativa de pared con plato incluido."),
    ("Soporte de celular", 5400, "Soporte ajustable para escritorio."),
    ("Organizador de escritorio", 8900, "Organizador modular para útiles."),
    ("Porta auriculares", 4800, "Soporte para auriculares con base estable."),
    ("Figura articulada", 7600, "Figura articulada impresa en PLA."),
    ("Juego de posavasos", 3900, "Set de cuatro posavasos con relieve."),
    ("Maceta autorriego", 9800, "Maceta con depósito de agua integrado."),
    ("Soporte de tablet", 6800, "Soporte plegable para tablet."),
    ("Lámpara lunar", 12500, "Lámpara decorativa con textura lunar."),
    ("Portalápices", 3600, "Portalápices hexagonal apilable."),
    ("Caja organizadora", 7200, "Caja con tapa y divisiones internas."),
    ("Soporte de joystick", 5900, "Base estable para control gamer."),
    ("Adorno geométrico", 4200, "Adorno de escritorio con diseño geométrico."),
    ("Protector de teclado", 3100, "Cubierta rígida para teclado compacto."),
    ("Miniatura de rol", 2800, "Miniatura de 28 mm para juegos de rol."),
    ("Repuesto de manija", 3500, "Manija de repuesto para cajón."),
    ("Soporte de parlante", 6100, "Soporte inclinado para parlantes."),
    ("Dispenser de cinta", 4400, "Dispenser de cinta adhesiva de escritorio."),
    ("Tope de puerta", 2900, "Tope de puerta con base antideslizante."),
]

PRODUCT_ADJECTIVES = [
    "minimalista",
    "geométrico",
    "hexagonal",
    "personalizado",
    "premium",
    "compacto",
    "modular",
    "texturado",
    "brillante",
    "rústico",
    "moderno",
    "infantil",
]

PRINTER_MODELS = [
    ("Bambu Lab", "A1"),
    ("Bambu Lab", "A1 mini"),
    ("Bambu Lab", "P1S"),
    ("Bambu Lab", "X1 Carbon"),
    ("Creality", "K1"),
    ("Creality", "K1 Max"),
    ("Creality", "Ender 3 V3"),
    ("Prusa", "MK4S"),
    ("Prusa", "Mini+"),
    ("Anycubic", "Kobra 3"),
    ("Elegoo", "Neptune 4 Pro"),
    ("Sovol", "SV06 Plus"),
    ("Qidi", "Plus4"),
    ("Artillery", "Sidewinder X4"),
]

SUPPLY_TEMPLATES = [
    ("Alcohol isopropílico", "litros", 8, 2),
    ("Guantes de nitrilo", "unidades", 120, 30),
    ("Cinta de papel", "unidades", 24, 6),
    ("Barras de pegamento", "unidades", 40, 10),
    ("Limas para impresión", "unidades", 18, 4),
    ("Pinzas de corte", "unidades", 12, 3),
    ("Hisopos de algodón", "unidades", 300, 60),
    ("Lubricante para ejes", "unidades", 6, 2),
    ("Espátulas metálicas", "unidades", 10, 2),
    ("Bolsas de embalaje", "unidades", 500, 100),
    ("Etiquetas térmicas", "rollos", 20, 5),
    ("Papel film", "rollos", 9, 3),
    ("Cajas de cartón", "unidades", 180, 40),
    ("Repuestos de boquilla 0.4", "unidades", 30, 8),
]

PRINT_DESCRIPTIONS = [
    "Figura decorativa para escritorio.",
    "Repuesto de pieza para electrodoméstico.",
    "Lote de soportes para auriculares.",
    "Maqueta de edificio para arquitectura.",
    "Prototipo de carcasa para producto electrónico.",
    "Pieza de recambio para máquina de café.",
    "Set de organizadores para taller.",
    "Modelo de prueba para ajuste de tolerancias.",
    "Pieza funcional con refuerzo interno.",
    "Lote de llaveros promocionales.",
    "Soporte a medida para herramienta.",
    "Decoración temática para evento.",
    "Componente de reemplazo para juguete.",
    "Base personalizada para trofeo.",
    "Pieza de encastre para mobiliario.",
]

NOTE_TEXTS = [
    "El cliente pidió confirmar el color antes de imprimir.",
    "Se ajustó la orientación de la pieza para reducir soportes.",
    "Pieza entregada en mano; cliente conforme.",
    "Se acordó retirar el viernes por la tarde.",
    "El archivo original tenía errores de malla y se reparó.",
    "El cliente consultó por una segunda unidad.",
    "Se agregó embalaje reforzado para envío.",
    "La impresión se reprogramó por mantenimiento de máquina.",
    "Se cobró una seña del 50% al confirmar el pedido.",
    "El cliente solicitó factura para el total.",
]


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Seed a large realistic dataset for performance testing."
    )
    parser.add_argument("--orders", type=int, default=3000)
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--customers", type=int, default=500)
    parser.add_argument("--products", type=int, default=48)
    parser.add_argument("--printers", type=int, default=8)
    parser.add_argument("--filaments", type=int, default=24)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument(
        "--reset",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Delete the test account's existing workshop data before seeding.",
    )
    return parser.parse_args()


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _money(value: float) -> float:
    return round(float(value), 2)


def _settings_for(filament_type: str) -> dict[str, Any]:
    settings = FILAMENT_TYPES[filament_type]
    return {
        "recommended_nozzle_temp_min": settings["nozzle"][0],
        "recommended_nozzle_temp_max": settings["nozzle"][1],
        "flow_ratio": 1.0,
        "nominal_diameter": 1.75,
        "plate_temperature": settings["plate"],
    }


def _build_filaments(
    user_id: uuid.UUID,
    count: int,
    rng: random.Random,
    now: datetime,
) -> list[Filament]:
    max_combinations = len(COLORS) * len(BRANDS) * len(FILAMENT_TYPES)
    if count > max_combinations:
        raise ValueError(f"--filaments must be <= {max_combinations}")
    seen: set[tuple[str, str, str]] = set()
    filaments: list[Filament] = []
    while len(filaments) < count:
        color_name, color_hex = rng.choice(COLORS)
        brand = rng.choice(BRANDS)
        filament_type = rng.choice(list(FILAMENT_TYPES))
        key = (color_name, brand, filament_type)
        if key in seen:
            continue
        seen.add(key)
        filaments.append(
            Filament(
                id=uuid.uuid4(),
                user_id=user_id,
                color_name=color_name,
                color_hex=color_hex,
                brand=brand,
                filament_type=filament_type,
                settings=_settings_for(filament_type),
                weight_grams=0,
                price_per_kg=_money(rng.uniform(18000, 52000)),
                min_stock_warning_grams=rng.choice([150, 200, 250, 300, 500]),
                is_active=True,
                created_at=now - timedelta(days=rng.randint(60, 900)),
                updated_at=now,
            )
        )
    return filaments


def _build_products(
    user_id: uuid.UUID,
    count: int,
    rng: random.Random,
    now: datetime,
) -> list[FixedProduct]:
    names: set[str] = set()
    products: list[FixedProduct] = []
    while len(products) < count:
        base, price, description = rng.choice(PRODUCT_TEMPLATES)
        adjective = rng.choice(PRODUCT_ADJECTIVES)
        name = f"{base} {adjective}"
        if name in names:
            name = f"{name} #{len(products) + 1}"
        names.add(name)
        products.append(
            FixedProduct(
                id=uuid.uuid4(),
                user_id=user_id,
                name=name.title(),
                description=description,
                price=_money(price * rng.uniform(0.8, 1.5)),
                stock_quantity=0,
                image_url=(
                    f"https://picsum.photos/seed/{uuid.uuid4().hex}/600/600"
                    if rng.random() < 0.35
                    else None
                ),
                is_active=rng.random() > 0.05,
                created_at=now - timedelta(days=rng.randint(30, 700)),
                updated_at=now,
            )
        )
    return products


def _build_printers(
    user_id: uuid.UUID,
    count: int,
    rng: random.Random,
    now: datetime,
) -> list[Printer]:
    models = PRINTER_MODELS[:]
    rng.shuffle(models)
    printers: list[Printer] = []
    for index in range(count):
        brand, model = models[index % len(models)]
        printers.append(
            Printer(
                id=uuid.uuid4(),
                user_id=user_id,
                name=f"{model} #{index + 1}",
                brand=brand,
                model=model,
                nozzle_sizes=rng.choice([["0.4"], ["0.4", "0.6"], ["0.2", "0.4", "0.6"]]),
                power_watts=rng.choice([250, 300, 350, 400, 500]),
                lifespan_hours=rng.choice([3000, 4000, 5000, 6000]),
                spare_parts_cost=_money(rng.uniform(80000, 240000)),
                notes="Máquina de producción." if rng.random() < 0.4 else None,
                is_active=rng.random() > 0.1,
                created_at=_aware(now - timedelta(days=rng.randint(30, 800))),
                updated_at=_aware(now),
            )
        )
    return printers


def _build_supplies(
    user_id: uuid.UUID,
    rng: random.Random,
    now: datetime,
) -> list[Supply]:
    supplies: list[Supply] = []
    for name, unit, quantity, minimum in SUPPLY_TEMPLATES:
        supplies.append(
            Supply(
                id=uuid.uuid4(),
                user_id=user_id,
                name=name,
                quantity=quantity,
                unit=unit,
                min_stock_warning=minimum,
                is_active=True,
                created_at=now - timedelta(days=rng.randint(60, 700)),
                updated_at=now,
            )
        )
    return supplies


def _build_customers(
    user_id: uuid.UUID,
    count: int,
    rng: random.Random,
    now: datetime,
    fake: Faker,
) -> list[Customer]:
    customers: list[Customer] = []
    for _ in range(count):
        if rng.random() < 0.18:
            name = fake.company()
        else:
            name = fake.name()
        created_at = now - timedelta(days=rng.randint(0, 800))
        customers.append(
            Customer(
                id=uuid.uuid4(),
                user_id=user_id,
                name=name,
                email=fake.email(),
                phone=fake.phone_number() if rng.random() < 0.8 else None,
                created_at=created_at,
                updated_at=created_at,
            )
        )
    return customers


def _day_weights(days: int) -> list[float]:
    weights: list[float] = []
    for index in range(days):
        day = date.today() - timedelta(days=days - 1 - index)
        growth = 0.55 + 1.05 * (index / max(days - 1, 1))
        weekday = 1.18 if day.weekday() < 5 else 0.52
        payday = 1.22 if day.day <= 5 else 1.0
        december = 1.15 if day.month == 12 else 1.0
        weights.append(max(0.05, growth * weekday * payday * december))
    return weights


def _random_created_at(
    day: date,
    rng: random.Random,
    now: datetime,
) -> datetime:
    hour_weights = [1, 1, 1, 1, 1, 1, 2, 2, 4, 5, 6, 6, 5, 5, 5, 5, 5, 5, 4, 3, 2, 2, 1, 1]
    hour = rng.choices(range(24), weights=hour_weights, k=1)[0]
    minute = rng.randint(0, 59)
    second = rng.randint(0, 59)
    value = datetime.combine(day, time(hour, minute, second))
    if value >= now:
        value = now - timedelta(minutes=rng.randint(5, 300))
    return value


def _pick_status(age_days: float, category: str, rng: random.Random) -> OrderStatuses:
    if age_days < 0.5:
        options = [
            (OrderStatuses.NEW, 30),
            (OrderStatuses.QUOTING, 30),
            (OrderStatuses.PRINTING, 24),
            (OrderStatuses.READY, 11),
            (OrderStatuses.CANCELLED, 5),
        ]
    elif age_days < 2:
        options = [
            (OrderStatuses.NEW, 8),
            (OrderStatuses.QUOTING, 18),
            (OrderStatuses.PRINTING, 24),
            (OrderStatuses.READY, 27),
            (OrderStatuses.DELIVERED, 18),
            (OrderStatuses.CANCELLED, 5),
        ]
    elif age_days < 7:
        options = [
            (OrderStatuses.QUOTING, 4),
            (OrderStatuses.PRINTING, 8),
            (OrderStatuses.READY, 10),
            (OrderStatuses.DELIVERED, 73),
            (OrderStatuses.CANCELLED, 5),
        ]
    elif age_days < 30:
        options = [
            (OrderStatuses.PRINTING, 1),
            (OrderStatuses.READY, 2),
            (OrderStatuses.DELIVERED, 90),
            (OrderStatuses.CANCELLED, 7),
        ]
    else:
        options = [
            (OrderStatuses.DELIVERED, 91),
            (OrderStatuses.CANCELLED, 9),
        ]
    if category == "product" and age_days >= 2 and age_days < 7:
        options = [
            (status, weight if status != OrderStatuses.DELIVERED else 88)
            for status, weight in options
        ]
    statuses, weights = zip(*options)
    return rng.choices(statuses, weights=weights, k=1)[0]


def _status_path(status: OrderStatuses, rng: random.Random) -> list[OrderStatuses]:
    if status == OrderStatuses.NEW:
        return [OrderStatuses.NEW]
    if status == OrderStatuses.CANCELLED:
        stage = rng.choices(
            [
                OrderStatuses.NEW,
                OrderStatuses.QUOTING,
                OrderStatuses.PRINTING,
                OrderStatuses.READY,
            ],
            weights=[2, 4, 3, 1],
            k=1,
        )[0]
        return STAGES[: STAGES.index(stage) + 1] + [OrderStatuses.CANCELLED]
    return STAGES[: STAGES.index(status) + 1]


def _transition_times(
    created_at: datetime,
    path: list[OrderStatuses],
    now: datetime,
    rng: random.Random,
) -> list[datetime]:
    if len(path) <= 1:
        return []
    times: list[datetime] = []
    cursor = created_at
    for _ in path[1:]:
        cursor += timedelta(hours=rng.uniform(1, 78))
        times.append(cursor)
    if times[-1] > now:
        span = max((now - created_at).total_seconds(), 1.0)
        original = max((times[-1] - created_at).total_seconds(), 1.0)
        ratio = min(1.0, span / original)
        times = [created_at + (value - created_at) * ratio for value in times]
    return times


def _build_budget(
    user_id: uuid.UUID,
    order: Order,
    filament: Filament,
    grams: float,
    printer: Printer,
    params: dict[str, Any],
    created_at: datetime,
    rng: random.Random,
) -> Budget:
    price_per_kg = float(filament.price_per_kg)
    enriched = [
        {
            "product_id": str(filament.id),
            "product_name": filament.color_name,
            "sku": f"{filament.filament_type}-{filament.color_name.upper()[:4]}",
            "grams": float(grams),
            "price_per_kg": price_per_kg,
            "cost": _money(grams / 1000 * price_per_kg),
        }
    ]
    machine = resolve_machine_params(printer, CURRENCY)
    hours = max(1, int(grams / rng.uniform(14, 28)))
    minutes = rng.randint(0, 59)
    assembly = rng.choice([0, 0, 0, 350, 600, 900])
    sanding = rng.choice([0, 0, 0, 250, 500])
    painting = rng.choice([0, 0, 0, 0, 700, 1200])
    margin_type = rng.choices(
        MARGIN_TYPES,
        weights=[8, 10, 8, 16, 40, 18],
        k=1,
    )[0]
    breakdown = calculate_breakdown(
        filament_items=enriched,
        manual_filament_cost=None,
        hours=hours,
        minutes=minutes,
        extra_costs=Decimal("0"),
        assembly_cost=Decimal(str(assembly)),
        sanding_cost=Decimal(str(sanding)),
        painting_cost=Decimal(str(painting)),
        margin_type=margin_type,
        margin_multiplier=None,
        manual_price=None,
        currency=CURRENCY,
        electricity_price_kwh=Decimal(str(params["electricity_price_kwh"])),
        error_margin_percent=Decimal(str(params["error_margin_percent"])),
        power_watts=machine["power_watts"],
        lifespan_hours=machine["lifespan_hours"],
        spare_parts_cost=machine["spare_parts_cost"],
    )
    order.total = breakdown["final_price"]
    return Budget(
        id=uuid.uuid4(),
        order_id=order.id,
        user_id=user_id,
        currency=CURRENCY,
        version=1,
        filament_items=enriched,
        manual_filament_cost=None,
        manual_grams=float(grams),
        hours=hours,
        minutes=minutes,
        extra_costs=0,
        assembly_cost=assembly,
        sanding_cost=sanding,
        painting_cost=painting,
        margin_type=margin_type,
        error_margin_percent=float(params["error_margin_percent"]),
        margin_multiplier=breakdown["margin_multiplier"],
        electricity_price_kwh=float(params["electricity_price_kwh"]),
        printer_id=printer.id,
        power_watts=float(machine["power_watts"]),
        lifespan_hours=float(machine["lifespan_hours"]),
        spare_parts_cost=float(machine["spare_parts_cost"]),
        final_price=breakdown["final_price"],
        manual_price=None,
        notes="Presupuesto generado automáticamente." if rng.random() < 0.2 else None,
        created_at=_aware(created_at),
        updated_at=_aware(created_at),
    )


def _build_dataset(
    user: User,
    args: argparse.Namespace,
    params: dict[str, Any],
    rng: random.Random,
    fake: Faker,
) -> dict[str, Any]:
    now = datetime.now()
    start = (now - timedelta(days=args.days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    filament_start = start - timedelta(days=120)
    product_start = start - timedelta(days=90)

    filaments = _build_filaments(user.id, args.filaments, rng, filament_start)
    products = _build_products(user.id, args.products, rng, product_start)
    printers = _build_printers(user.id, args.printers, rng, start)
    supplies = _build_supplies(user.id, rng, start)
    customers = _build_customers(user.id, args.customers, rng, start, fake)

    stock_movements: list[StockMovement] = []
    product_movements: list[ProductStockMovement] = []
    filament_delta: dict[uuid.UUID, float] = defaultdict(float)
    product_delta: dict[uuid.UUID, float] = defaultdict(float)
    supply_delta: dict[uuid.UUID, float] = defaultdict(float)

    for filament in filaments:
        initial = rng.uniform(6000, 24000)
        filament_delta[filament.id] += initial
        stock_movements.append(
            StockMovement(
                id=uuid.uuid4(),
                user_id=user.id,
                filament_id=filament.id,
                movement_type="adjustment",
                quantity_grams=_money(initial),
                created_by_user_id=user.id,
                notes="Stock inicial de performance seed.",
                created_at=filament_start,
            )
        )
    for product in products:
        initial = rng.uniform(120, 900)
        product_delta[product.id] += initial
        product_movements.append(
            ProductStockMovement(
                id=uuid.uuid4(),
                user_id=user.id,
                product_id=product.id,
                movement_type="adjustment",
                quantity=_money(initial),
                created_by_user_id=user.id,
                notes="Stock inicial de performance seed.",
                created_at=product_start,
            )
        )

    for supply in supplies:
        initial = float(supply.quantity)
        supply_delta[supply.id] += initial
        stock_movements.append(
            StockMovement(
                id=uuid.uuid4(),
                user_id=user.id,
                supply_id=supply.id,
                movement_type="adjustment",
                quantity=initial,
                unit=supply.unit,
                created_by_user_id=user.id,
                notes="Stock inicial de performance seed.",
                created_at=start - timedelta(days=45),
            )
        )
        for _ in range(rng.randint(2, 8)):
            used = min(initial * rng.uniform(0.05, 0.25), initial)
            supply_delta[supply.id] -= used
            stock_movements.append(
                StockMovement(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    supply_id=supply.id,
                    movement_type="consumption",
                    quantity=-_money(used),
                    unit=supply.unit,
                    created_by_user_id=user.id,
                    notes="Consumo de producción.",
                    created_at=_random_created_at(
                        (start + timedelta(days=rng.randint(0, args.days - 1))).date(),
                        rng,
                        now,
                    ),
                )
            )

    for filament in filaments:
        for _ in range(rng.randint(1, 4)):
            added = rng.uniform(4000, 16000)
            filament_delta[filament.id] += added
            stock_movements.append(
                StockMovement(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    filament_id=filament.id,
                    movement_type="adjustment",
                    quantity_grams=_money(added),
                    created_by_user_id=user.id,
                    notes="Reposición de stock.",
                    created_at=_random_created_at(
                        (start + timedelta(days=rng.randint(0, args.days - 1))).date(),
                        rng,
                        now,
                    ),
                )
            )
    for product in products:
        for _ in range(rng.randint(0, 3)):
            added = rng.uniform(20, 180)
            product_delta[product.id] += added
            product_movements.append(
                ProductStockMovement(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    product_id=product.id,
                    movement_type="adjustment",
                    quantity=_money(added),
                    created_by_user_id=user.id,
                    notes="Reposición de stock.",
                    created_at=_random_created_at(
                        (start + timedelta(days=rng.randint(0, args.days - 1))).date(),
                        rng,
                        now,
                    ),
                )
            )

    orders: list[Order] = []
    histories: list[OrderStatusHistory] = []
    notes: list[OrderNote] = []
    budgets: list[Budget] = []
    queue_items: list[PrinterQueueItem] = []
    maintenance: list[PrinterMaintenance] = []

    for printer in printers:
        for _ in range(rng.randint(1, 4)):
            maintenance.append(
                PrinterMaintenance(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    printer_id=printer.id,
                    maintenance_type=rng.choice(
                        ["cleaning", "calibration", "repair", "cleaning", "repair"]
                    ),
                    maintenance_date=(
                        start + timedelta(days=rng.randint(0, args.days - 1))
                    ).date(),
                    description=fake.sentence(nb_words=10),
                    cost=_money(rng.uniform(0, 18000)),
                    created_at=_aware(
                        _random_created_at(
                            (start + timedelta(days=rng.randint(0, args.days - 1))).date(),
                            rng,
                            now,
                        )
                    ),
                )
            )

    customer_weights = [1.0 / ((index + 1) ** 0.7) for index in range(len(customers))]
    rng.shuffle(customer_weights)

    day_offsets = rng.choices(range(args.days), weights=_day_weights(args.days), k=args.orders)
    counts = Counter(day_offsets)
    active_print_orders: list[tuple[Order, datetime]] = []

    for day_index in range(args.days):
        day = (start + timedelta(days=day_index)).date()
        for _ in range(counts.get(day_index, 0)):
            created_at = _random_created_at(day, rng, now)
            age_days = max((now - created_at).total_seconds() / 86400, 0.0)
            category = "product" if rng.random() < 0.45 else "print"
            status = _pick_status(age_days, category, rng)
            customer = rng.choices(customers, weights=customer_weights, k=1)[0]
            path = _status_path(status, rng)
            times = _transition_times(created_at, path, now, rng)
            updated_at = times[-1] if times else created_at
            type_of_delivery = "Delivery" if rng.random() < 0.32 else "Presencial acordado"
            delivery_embalaje = _money(rng.uniform(300, 2200)) if type_of_delivery == "Delivery" else None
            delivery_precio_envio = _money(rng.uniform(2500, 9000)) if type_of_delivery == "Delivery" else None

            if category == "print":
                needs_modelling = rng.random() < 0.18
                work_type = "diseno_3d" if needs_modelling else "impresion_3d"
                filament = rng.choice(filaments)
                grams = _money(rng.uniform(18, 720))
                order = Order(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    customer_id=customer.id,
                    work_type=work_type,
                    description=rng.choice(PRINT_DESCRIPTIONS),
                    files=(
                        [
                            {
                                "filename": f"{fake.slug()}.stl",
                                "url": f"https://storage.example.com/{uuid.uuid4().hex}.stl",
                            }
                        ]
                        if rng.random() < 0.78
                        else None
                    ),
                    status=status,
                    client_notified=status != OrderStatuses.NEW,
                    order_category="print",
                    needs_3d_printing=True,
                    needs_3d_modelling=needs_modelling,
                    dimensions=f"{rng.randint(3, 30)} x {rng.randint(3, 30)} x {rng.randint(2, 30)} cm",
                    type_of_delivery=type_of_delivery,
                    delivery_embalaje=delivery_embalaje,
                    delivery_precio_envio=delivery_precio_envio,
                    filament_id=filament.id,
                    grams_estimated=grams,
                    fixed_product_id=None,
                    line_items=None,
                    total=None,
                    created_at=created_at,
                    updated_at=updated_at,
                )
                printing_time = None
                if OrderStatuses.PRINTING in path:
                    printing_time = times[path.index(OrderStatuses.PRINTING) - 1]
                if printing_time is not None:
                    consumption_at = printing_time + timedelta(minutes=rng.randint(1, 120))
                    stock_movements.append(
                        StockMovement(
                            id=uuid.uuid4(),
                            user_id=user.id,
                            filament_id=filament.id,
                            movement_type="consumption",
                            quantity_grams=-grams,
                            order_id=order.id,
                            created_by_user_id=user.id,
                            created_at=consumption_at,
                        )
                    )
                    filament_delta[filament.id] -= grams
                    if status == OrderStatuses.CANCELLED and path[-2] == OrderStatuses.PRINTING:
                        reverse_at = min(now, consumption_at + timedelta(hours=rng.uniform(1, 36)))
                        stock_movements.append(
                            StockMovement(
                                id=uuid.uuid4(),
                                user_id=user.id,
                                filament_id=filament.id,
                                movement_type="reversal",
                                quantity_grams=grams,
                                order_id=order.id,
                                created_by_user_id=user.id,
                                created_at=reverse_at,
                            )
                        )
                        filament_delta[filament.id] += grams
                budget_chance = {
                    OrderStatuses.NEW: 0.0,
                    OrderStatuses.QUOTING: 0.55,
                    OrderStatuses.PRINTING: 0.86,
                    OrderStatuses.READY: 0.88,
                    OrderStatuses.DELIVERED: 0.84,
                    OrderStatuses.CANCELLED: 0.45 if OrderStatuses.QUOTING in path else 0.05,
                }[status]
                if rng.random() < budget_chance:
                    quoting_index = (
                        path.index(OrderStatuses.QUOTING)
                        if OrderStatuses.QUOTING in path
                        else 0
                    )
                    quote_time = times[quoting_index - 1] if quoting_index > 0 else created_at
                    budget_at = min(now, quote_time + timedelta(hours=rng.uniform(1, 48)))
                    budgets.append(
                        _build_budget(
                            user.id,
                            order,
                            filament,
                            grams,
                            rng.choice(printers),
                            params,
                            budget_at,
                            rng,
                        )
                    )
                if status == OrderStatuses.PRINTING and printing_time is not None:
                    active_print_orders.append((order, printing_time))
                if status in {OrderStatuses.READY, OrderStatuses.DELIVERED} and printing_time is not None:
                    ready_index = (
                        path.index(OrderStatuses.READY)
                        if OrderStatuses.READY in path
                        else len(times)
                    )
                    ready_time = (
                        times[ready_index - 1] if ready_index > 0 and ready_index <= len(times) else updated_at
                    )
                    queue_items.append(
                        PrinterQueueItem(
                            id=uuid.uuid4(),
                            user_id=user.id,
                            printer_id=rng.choice(printers).id,
                            order_id=order.id,
                            source="order",
                            title=f"Pedido #{str(order.id)[:8]}",
                            notes=None,
                            status="done",
                            created_at=_aware(printing_time),
                            updated_at=_aware(ready_time),
                            completed_at=_aware(ready_time),
                        )
                    )
                if status == OrderStatuses.CANCELLED and printing_time is not None:
                    queue_items.append(
                        PrinterQueueItem(
                            id=uuid.uuid4(),
                            user_id=user.id,
                            printer_id=rng.choice(printers).id,
                            order_id=order.id,
                            source="order",
                            title=f"Pedido #{str(order.id)[:8]}",
                            notes="Cancelado por el cliente.",
                            status="cancelled",
                            created_at=_aware(printing_time),
                            updated_at=_aware(updated_at),
                            completed_at=_aware(updated_at),
                        )
                    )
            else:
                line_items = []
                total = 0.0
                item_count = rng.choices(
                    [1, 1, 1, 2, 3], weights=[45, 25, 10, 15, 5], k=1
                )[0]
                chosen_products = rng.sample(
                    products, k=min(len(products), item_count)
                )
                for product in chosen_products:
                    quantity = rng.choices([1, 1, 2, 3, 4, 5], weights=[45, 20, 15, 10, 6, 4], k=1)[0]
                    unit_price = float(product.price)
                    line_items.append(
                        {
                            "product_id": str(product.id),
                            "name": product.name,
                            "quantity": quantity,
                            "unit_price": unit_price,
                        }
                    )
                    total += unit_price * quantity
                order = Order(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    customer_id=customer.id,
                    work_type="product",
                    description=f"Venta de {', '.join(item['name'] for item in line_items)}.",
                    files=None,
                    status=status,
                    client_notified=status != OrderStatuses.NEW,
                    order_category="product",
                    needs_3d_printing=False,
                    needs_3d_modelling=False,
                    dimensions=None,
                    type_of_delivery=type_of_delivery,
                    delivery_embalaje=delivery_embalaje,
                    delivery_precio_envio=delivery_precio_envio,
                    filament_id=None,
                    grams_estimated=None,
                    fixed_product_id=uuid.UUID(line_items[0]["product_id"]),
                    line_items=line_items,
                    total=_money(total),
                    created_at=created_at,
                    updated_at=updated_at,
                )
                if OrderStatuses.READY in path:
                    ready_index = path.index(OrderStatuses.READY)
                    ready_time = times[ready_index - 1]
                    for item in line_items:
                        product_id = uuid.UUID(item["product_id"])
                        product_movements.append(
                            ProductStockMovement(
                                id=uuid.uuid4(),
                                user_id=user.id,
                                product_id=product_id,
                                movement_type="consumption",
                                quantity=-float(item["quantity"]),
                                order_id=order.id,
                                created_by_user_id=user.id,
                                created_at=ready_time,
                            )
                        )
                        product_delta[product_id] -= float(item["quantity"])
                    if status == OrderStatuses.CANCELLED:
                        reverse_at = min(now, ready_time + timedelta(hours=rng.uniform(1, 48)))
                        for item in line_items:
                            product_id = uuid.UUID(item["product_id"])
                            product_movements.append(
                                ProductStockMovement(
                                    id=uuid.uuid4(),
                                    user_id=user.id,
                                    product_id=product_id,
                                    movement_type="reversal",
                                    quantity=float(item["quantity"]),
                                    order_id=order.id,
                                    created_by_user_id=user.id,
                                    created_at=reverse_at,
                                )
                            )
                            product_delta[product_id] += float(item["quantity"])

            orders.append(order)
            for index in range(len(path) - 1):
                histories.append(
                    OrderStatusHistory(
                        id=uuid.uuid4(),
                        order_id=order.id,
                        from_status=path[index],
                        to_status=path[index + 1],
                        changed_by_user_id=user.id,
                        created_at=times[index],
                    )
                )
            if rng.random() < 0.18:
                note_at = min(now, created_at + timedelta(hours=rng.uniform(1, 72)))
                notes.append(
                    OrderNote(
                        id=uuid.uuid4(),
                        order_id=order.id,
                        content=rng.choice(NOTE_TEXTS),
                        created_at=note_at,
                    )
                )

    for order, printing_time in active_print_orders:
        if rng.random() < 0.72:
            queue_items.append(
                PrinterQueueItem(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    printer_id=rng.choice(printers).id,
                    order_id=order.id,
                    source="order",
                    title=f"Pedido #{str(order.id)[:8]}",
                    notes="En cola de impresión.",
                    status="queued",
                    created_at=_aware(printing_time),
                    updated_at=_aware(printing_time),
                    completed_at=None,
                )
            )

    for index in range(max(20, args.orders // 40)):
        created_at = _random_created_at(
            (start + timedelta(days=rng.randint(0, args.days - 1))).date(),
            rng,
            now,
        )
        is_done = rng.random() < 0.45
        queue_items.append(
            PrinterQueueItem(
                id=uuid.uuid4(),
                user_id=user.id,
                printer_id=rng.choice(printers).id,
                order_id=None,
                source="manual",
                title=f"Lote manual {fake.word().title()} {index + 1}",
                notes="Trabajo interno de taller.",
                status="done" if is_done else "queued",
                created_at=_aware(created_at),
                updated_at=_aware(created_at),
                completed_at=_aware(created_at + timedelta(hours=rng.uniform(2, 24))) if is_done else None,
            )
        )

    for filament in filaments:
        filament.weight_grams = _money(max(0.0, filament_delta[filament.id]))
        filament.updated_at = now
    for product in products:
        product.stock_quantity = _money(max(0.0, product_delta[product.id]))
        product.updated_at = now
    for supply in supplies:
        supply.quantity = _money(max(0.0, supply_delta[supply.id]))
        supply.updated_at = now

    return {
        "filaments": filaments,
        "products": products,
        "printers": printers,
        "supplies": supplies,
        "customers": customers,
        "orders": orders,
        "histories": histories,
        "notes": notes,
        "budgets": budgets,
        "stock_movements": stock_movements,
        "product_movements": product_movements,
        "queue_items": queue_items,
        "maintenance": maintenance,
    }


async def _ensure_statuses(session) -> None:
    for name in OrderStatuses:
        exists = await session.execute(
            select(OrderStatus).where(OrderStatus.name == name)
        )
        if exists.scalar_one_or_none() is None:
            session.add(OrderStatus(name=name))
    await session.flush()


async def _reset_user_data(session, user_id: uuid.UUID) -> None:
    order_ids = select(Order.id).where(Order.user_id == user_id)
    await session.execute(
        delete(OrderStatusHistory).where(OrderStatusHistory.order_id.in_(order_ids))
    )
    await session.execute(delete(OrderNote).where(OrderNote.order_id.in_(order_ids)))
    await session.execute(delete(Budget).where(Budget.user_id == user_id))
    await session.execute(delete(PrinterQueueItem).where(PrinterQueueItem.user_id == user_id))
    await session.execute(delete(StockMovement).where(StockMovement.user_id == user_id))
    await session.execute(
        delete(ProductStockMovement).where(ProductStockMovement.user_id == user_id)
    )
    await session.execute(delete(Order).where(Order.user_id == user_id))
    await session.execute(delete(Customer).where(Customer.user_id == user_id))
    await session.execute(delete(Filament).where(Filament.user_id == user_id))
    await session.execute(delete(FixedProduct).where(FixedProduct.user_id == user_id))
    await session.execute(delete(Supply).where(Supply.user_id == user_id))
    await session.execute(
        delete(PrinterMaintenance).where(PrinterMaintenance.user_id == user_id)
    )
    await session.execute(delete(Printer).where(Printer.user_id == user_id))
    await session.execute(delete(StoreToken).where(StoreToken.user_id == user_id))
    await session.execute(
        delete(BudgetParameters).where(BudgetParameters.user_id == user_id)
    )
    await session.flush()


async def _flush_chunks(
    session,
    dataset: dict[str, Any],
    batch_size: int = 300,
) -> None:
    scalar_keys = [
        "filaments",
        "products",
        "printers",
        "supplies",
        "customers",
        "maintenance",
    ]
    for key in scalar_keys:
        rows = dataset[key]
        for start in range(0, len(rows), batch_size):
            session.add_all(rows[start : start + batch_size])
            await session.flush()

    session.add_all(
        [row for row in dataset["stock_movements"] if row.order_id is None]
    )
    session.add_all(
        [row for row in dataset["product_movements"] if row.order_id is None]
    )
    session.add_all([row for row in dataset["queue_items"] if row.order_id is None])
    await session.flush()

    for start in range(0, len(dataset["orders"]), batch_size):
        orders = dataset["orders"][start : start + batch_size]
        order_ids = {order.id for order in orders}
        session.add_all(orders)
        await session.flush()
        session.add_all(
            [row for row in dataset["histories"] if row.order_id in order_ids]
        )
        session.add_all(
            [row for row in dataset["notes"] if row.order_id in order_ids]
        )
        session.add_all(
            [row for row in dataset["budgets"] if row.order_id in order_ids]
        )
        session.add_all(
            [
                row
                for row in dataset["stock_movements"]
                if row.order_id is not None and row.order_id in order_ids
            ]
        )
        session.add_all(
            [
                row
                for row in dataset["product_movements"]
                if row.order_id is not None and row.order_id in order_ids
            ]
        )
        session.add_all(
            [
                row
                for row in dataset["queue_items"]
                if row.order_id is not None and row.order_id in order_ids
            ]
        )
        await session.flush()


async def seed(args: argparse.Namespace) -> dict[str, int]:
    rng = random.Random(args.seed)
    fake = Faker("es_AR")
    fake.seed_instance(args.seed)

    async with ASYNC_SESSION() as session:
        await _ensure_statuses(session)

        result = await session.execute(select(User).where(User.email == TEST_EMAIL))
        user = result.scalar_one_or_none()
        if user is not None:
            if not args.reset:
                raise RuntimeError(
                    f"{TEST_EMAIL} already has data; rerun with --reset to replace it."
                )
            print(f"Resetting workshop data for {TEST_EMAIL}...")
            await _reset_user_data(session, user.id)
            user.name = "Taller de Prueba"
            user.business_name = "Flayer Performance Lab"
            user.hashed_password = bcrypt.hashpw(
                TEST_PASSWORD.encode(), bcrypt.gensalt()
            ).decode()
            user.primary_color = "#FF8400"
            user.currency = CURRENCY
            await session.flush()
        else:
            user = User(
                id=uuid.uuid4(),
                email=TEST_EMAIL,
                name="Taller de Prueba",
                business_name="Flayer Performance Lab",
                hashed_password=bcrypt.hashpw(
                    TEST_PASSWORD.encode(), bcrypt.gensalt()
                ).decode(),
                primary_color="#FF8400",
                currency=CURRENCY,
            )
            session.add(user)
            await session.flush()

        for currency in ALL_CURRENCIES:
            await get_budget_parameters(session, user.id, currency)
        params = await get_budget_parameters(session, user.id, CURRENCY)
        session.add(
            StoreToken(
                id=uuid.uuid4(),
                user_id=user.id,
                token=uuid.uuid4().hex,
            )
        )
        await session.flush()

        dataset = _build_dataset(user, args, params, rng, fake)
        await _flush_chunks(session, dataset)
        await session.commit()

    return {
        "orders": len(dataset["orders"]),
        "customers": len(dataset["customers"]),
        "products": len(dataset["products"]),
        "filaments": len(dataset["filaments"]),
        "printers": len(dataset["printers"]),
        "supplies": len(dataset["supplies"]),
        "budgets": len(dataset["budgets"]),
        "status_history": len(dataset["histories"]),
        "stock_movements": len(dataset["stock_movements"]),
        "product_movements": len(dataset["product_movements"]),
        "queue_items": len(dataset["queue_items"]),
        "maintenance": len(dataset["maintenance"]),
        "notes": len(dataset["notes"]),
    }


async def main() -> None:
    args = _parse_args()
    if args.orders < 1:
        raise SystemExit("--orders must be >= 1")
    if args.days < 1:
        raise SystemExit("--days must be >= 1")
    if args.customers < 1:
        raise SystemExit("--customers must be >= 1")
    if args.products < 1:
        raise SystemExit("--products must be >= 1")
    if args.printers < 1:
        raise SystemExit("--printers must be >= 1")
    if args.filaments < 1:
        raise SystemExit("--filaments must be >= 1")
    print(
        f"Seeding {args.orders} orders over {args.days} days for {TEST_EMAIL} "
        f"({args.customers} customers, {args.products} products, "
        f"{args.filaments} filaments, {args.printers} printers)..."
    )
    try:
        counts = await seed(args)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        await ENGINE.dispose()
    print(f"  Account: {TEST_EMAIL} / {TEST_PASSWORD}")
    for label, count in counts.items():
        print(f"  {label.replace('_', ' ').capitalize()}: {count}")


if __name__ == "__main__":
    asyncio.run(main())
