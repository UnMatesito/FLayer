import asyncio
from datetime import date, timedelta

import bcrypt
from faker import Faker
from sqlalchemy import select

from backend.database import get_async_session, get_engine
from backend.models import (
    Budget,
    Customer,
    Filament,
    FixedProduct,
    Order,
    OrderNote,
    OrderStatus,
    OrderStatuses,
    OrderStatusHistory,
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
    budget_calculator,
    get_budget_parameters,
    resolve_machine_params,
)

engine = get_engine()
async_session = get_async_session()

fake = Faker("es-MX")

ADMIN_EMAIL = "admin@flayer.com"
ADMIN_PASSWORD = "admin123"
STATUSES = list(OrderStatuses)


async def _ensure_statuses(session) -> None:
    for name in STATUSES:
        existing = await session.execute(
            select(OrderStatus).where(OrderStatus.name == name)
        )
        if existing.scalar_one_or_none() is None:
            session.add(OrderStatus(name=name))
    await session.flush()


async def _seed_demo_data(session, admin: User) -> dict[str, int]:
    for currency in ALL_CURRENCIES:
        await get_budget_parameters(session, admin.id, currency)

    session.add(StoreToken(user_id=admin.id))

    filaments = [
        Filament(
            user_id=admin.id,
            color_name="Negro",
            color_hex="#111111",
            brand="Bambu Lab",
            filament_type="PLA",
            weight_grams=780,
            price_per_kg=25000,
            min_stock_warning_grams=200,
            settings={
                "recommended_nozzle_temp_min": 190,
                "recommended_nozzle_temp_max": 220,
                "flow_ratio": 0.98,
                "nominal_diameter": 1.75,
                "plate_temperature": 60,
            },
        ),
        Filament(
            user_id=admin.id,
            color_name="Blanco",
            color_hex="#FFFFFF",
            brand="Bambu Lab",
            filament_type="PLA",
            weight_grams=1000,
            price_per_kg=25000,
            min_stock_warning_grams=200,
            settings={
                "recommended_nozzle_temp_min": 190,
                "recommended_nozzle_temp_max": 220,
                "flow_ratio": 0.98,
                "nominal_diameter": 1.75,
                "plate_temperature": 60,
            },
        ),
        Filament(
            user_id=admin.id,
            color_name="Rojo",
            color_hex="#D32F2F",
            brand="Creality",
            filament_type="PETG",
            weight_grams=150,
            price_per_kg=28000,
            min_stock_warning_grams=200,
            settings={
                "recommended_nozzle_temp_min": 230,
                "recommended_nozzle_temp_max": 250,
                "flow_ratio": 1.0,
                "nominal_diameter": 1.75,
                "plate_temperature": 80,
            },
        ),
    ]
    session.add_all(filaments)

    supplies = [
        Supply(
            user_id=admin.id,
            name="Alcohol isopropílico",
            quantity=4,
            unit="litros",
            min_stock_warning=1,
        ),
        Supply(
            user_id=admin.id,
            name="Guantes de nitrilo",
            quantity=18,
            unit="unidades",
            min_stock_warning=20,
        ),
    ]
    session.add_all(supplies)

    products = [
        FixedProduct(
            user_id=admin.id,
            name="Llavero personalizado",
            description="Llavero impreso en PLA con nombre grabado.",
            price=4500,
            stock_quantity=12,
        ),
        FixedProduct(
            user_id=admin.id,
            name="Maceta geométrica",
            description="Maceta decorativa de 10 cm de diámetro.",
            price=7800,
            stock_quantity=3,
        ),
        FixedProduct(
            user_id=admin.id,
            name="Soporte para celular",
            description="Soporte ajustable para escritorio.",
            price=6200,
            stock_quantity=0,
        ),
    ]
    session.add_all(products)

    printers = [
        Printer(
            user_id=admin.id,
            name="Bambu A1",
            brand="Bambu Lab",
            model="A1",
            nozzle_sizes=["0.4"],
            power_watts=350,
            lifespan_hours=4000,
            spare_parts_cost=150000,
            notes="Impresora principal del taller.",
        ),
        Printer(
            user_id=admin.id,
            name="Creality K1",
            brand="Creality",
            model="K1",
            nozzle_sizes=["0.4", "0.6"],
            power_watts=350,
            lifespan_hours=5000,
            spare_parts_cost=120000,
            notes="Reservada para piezas grandes.",
        ),
    ]
    session.add_all(printers)
    await session.flush()

    maintenance = [
        PrinterMaintenance(
            user_id=admin.id,
            printer_id=printers[0].id,
            maintenance_type="cleaning",
            maintenance_date=date.today() - timedelta(days=5),
            description="Limpieza de boquilla y nivelación de cama.",
            cost=2500,
        ),
        PrinterMaintenance(
            user_id=admin.id,
            printer_id=printers[1].id,
            maintenance_type="nozzle_replacement",
            maintenance_date=date.today() - timedelta(days=12),
            description="Cambio de boquilla de 0.4 mm.",
            cost=9000,
        ),
    ]
    session.add_all(maintenance)

    customers = [
        Customer(
            user_id=admin.id,
            name=fake.name(),
            email=fake.email(),
            phone=fake.phone_number() if fake.boolean() else None,
        )
        for _ in range(3)
    ]
    session.add_all(customers)
    await session.flush()

    print_new = Order(
        user_id=admin.id,
        customer_id=customers[0].id,
        work_type="impresion_3d",
        description="Figura decorativa de 15 cm para escritorio.",
        files=[{"filename": "figura.stl", "url": f"https://storage.example.com/{fake.uuid4()}.stl"}],
        status=OrderStatuses.NEW,
        client_notified=False,
        order_category="print",
        needs_3d_printing=True,
        needs_3d_modelling=False,
        dimensions="15 x 10 x 8 cm",
        type_of_delivery="Presencial acordado",
        filament_id=filaments[0].id,
        grams_estimated=95,
    )
    print_quoting = Order(
        user_id=admin.id,
        customer_id=customers[1].id,
        work_type="diseno_3d",
        description="Modelado de pieza de repuesto para electrodoméstico.",
        files=None,
        status=OrderStatuses.QUOTING,
        client_notified=True,
        order_category="print",
        needs_3d_printing=False,
        needs_3d_modelling=True,
        dimensions="6 x 4 x 3 cm",
        type_of_delivery="Delivery",
        filament_id=filaments[1].id,
        grams_estimated=40,
    )
    print_printing = Order(
        user_id=admin.id,
        customer_id=customers[2].id,
        work_type="impresion_3d",
        description="Lote de 5 soportes para auriculares.",
        files=[{"filename": "soporte.stl", "url": f"https://storage.example.com/{fake.uuid4()}.stl"}],
        status=OrderStatuses.PRINTING,
        client_notified=True,
        order_category="print",
        needs_3d_printing=True,
        needs_3d_modelling=False,
        dimensions="10 x 10 x 12 cm",
        type_of_delivery="Delivery",
        delivery_embalaje=1500,
        delivery_precio_envio=4500,
        filament_id=filaments[2].id,
        grams_estimated=210,
    )
    product_ready = Order(
        user_id=admin.id,
        customer_id=customers[0].id,
        work_type="product",
        description="Dos llaveros personalizados con nombre.",
        files=None,
        status=OrderStatuses.READY,
        client_notified=True,
        order_category="product",
        needs_3d_printing=False,
        needs_3d_modelling=False,
        type_of_delivery="Presencial acordado",
        fixed_product_id=products[0].id,
        line_items=[
            {
                "product_id": str(products[0].id),
                "name": products[0].name,
                "quantity": 2,
                "unit_price": float(products[0].price),
            }
        ],
        total=9000,
    )
    product_delivered = Order(
        user_id=admin.id,
        customer_id=customers[1].id,
        work_type="product",
        description="Maceta geométrica entregada en el taller.",
        files=None,
        status=OrderStatuses.DELIVERED,
        client_notified=True,
        order_category="product",
        needs_3d_printing=False,
        needs_3d_modelling=False,
        type_of_delivery="Presencial acordado",
        fixed_product_id=products[1].id,
        line_items=[
            {
                "product_id": str(products[1].id),
                "name": products[1].name,
                "quantity": 1,
                "unit_price": float(products[1].price),
            }
        ],
        total=7800,
    )
    print_cancelled = Order(
        user_id=admin.id,
        customer_id=customers[2].id,
        work_type="impresion_3d",
        description="Pedido cancelado por el cliente antes de imprimir.",
        files=None,
        status=OrderStatuses.CANCELLED,
        client_notified=False,
        order_category="print",
        needs_3d_printing=True,
        needs_3d_modelling=False,
        dimensions="20 x 20 x 20 cm",
        type_of_delivery="Presencial acordado",
        filament_id=filaments[0].id,
        grams_estimated=150,
    )
    orders = [
        print_new,
        print_quoting,
        print_printing,
        product_ready,
        product_delivered,
        print_cancelled,
    ]
    session.add_all(orders)
    await session.flush()

    notes = [
        OrderNote(
            order_id=print_new.id,
            content="Cliente consultó si se puede imprimir en color cobre; se acordó negro estándar.",
        ),
        OrderNote(
            order_id=print_printing.id,
            content="Pieza 3 de 5 terminada sin fallas.",
        ),
        OrderNote(
            order_id=product_delivered.id,
            content="Entregado en mano; el cliente quedó conforme.",
        ),
    ]
    session.add_all(notes)

    history = [
        OrderStatusHistory(
            order_id=product_delivered.id,
            from_status=OrderStatuses.NEW,
            to_status=OrderStatuses.QUOTING,
            changed_by_user_id=admin.id,
        ),
        OrderStatusHistory(
            order_id=product_delivered.id,
            from_status=OrderStatuses.QUOTING,
            to_status=OrderStatuses.PRINTING,
            changed_by_user_id=admin.id,
        ),
        OrderStatusHistory(
            order_id=product_delivered.id,
            from_status=OrderStatuses.PRINTING,
            to_status=OrderStatuses.READY,
            changed_by_user_id=admin.id,
        ),
        OrderStatusHistory(
            order_id=product_delivered.id,
            from_status=OrderStatuses.READY,
            to_status=OrderStatuses.DELIVERED,
            changed_by_user_id=admin.id,
        ),
    ]
    session.add_all(history)

    params = await get_budget_parameters(session, admin.id, "ARS")
    machine = resolve_machine_params(printers[0], "ARS")
    calc = await budget_calculator.calculate_create(
        db=session,
        filament_items=[{"product_id": str(filaments[2].id), "grams": 210.0}],
        manual_filament_cost=None,
        hours=3,
        minutes=30,
        extra_costs=0,
        assembly_cost=500,
        sanding_cost=0,
        painting_cost=0,
        margin_type="retail",
        margin_multiplier=None,
        manual_price=None,
        currency="ARS",
        electricity_price_kwh=params["electricity_price_kwh"],
        error_margin_percent=params["error_margin_percent"],
        power_watts=machine["power_watts"],
        lifespan_hours=machine["lifespan_hours"],
        spare_parts_cost=machine["spare_parts_cost"],
    )
    budget = Budget(
        order_id=print_printing.id,
        user_id=admin.id,
        currency="ARS",
        version=1,
        filament_items=calc["filament_items"],
        manual_grams=210,
        hours=3,
        minutes=30,
        extra_costs=0,
        assembly_cost=500,
        sanding_cost=0,
        painting_cost=0,
        margin_type="retail",
        error_margin_percent=calc["error_margin_percent"],
        margin_multiplier=calc["margin_multiplier"],
        electricity_price_kwh=params["electricity_price_kwh"],
        printer_id=printers[0].id,
        power_watts=machine["power_watts"],
        lifespan_hours=machine["lifespan_hours"],
        spare_parts_cost=machine["spare_parts_cost"],
        final_price=calc["final_price"],
        notes="Presupuesto inicial aprobado por el cliente.",
    )
    session.add(budget)

    queue_items = [
        PrinterQueueItem(
            user_id=admin.id,
            printer_id=printers[0].id,
            order_id=print_printing.id,
            source="order",
            title=f"Pedido #{str(print_printing.id)[:8]}",
            notes="Impresión nocturna.",
        ),
        PrinterQueueItem(
            user_id=admin.id,
            printer_id=printers[1].id,
            source="manual",
            title="Lote de llaveros promocionales",
            notes="5 unidades para la próxima feria.",
        ),
    ]
    session.add_all(queue_items)

    movements = [
        StockMovement(
            user_id=admin.id,
            filament_id=filament.id,
            movement_type="adjustment",
            quantity_grams=float(filament.weight_grams),
            created_by_user_id=admin.id,
            notes="Stock inicial.",
        )
        for filament in filaments
    ]
    movements += [
        StockMovement(
            user_id=admin.id,
            supply_id=supply.id,
            movement_type="adjustment",
            quantity=float(supply.quantity),
            unit=supply.unit,
            created_by_user_id=admin.id,
            notes="Stock inicial.",
        )
        for supply in supplies
    ]
    session.add_all(movements)

    product_movements = [
        ProductStockMovement(
            user_id=admin.id,
            product_id=product.id,
            movement_type="adjustment",
            quantity=float(product.stock_quantity),
            created_by_user_id=admin.id,
            notes="Stock inicial.",
        )
        for product in products
        if float(product.stock_quantity) > 0
    ]
    session.add_all(product_movements)

    await session.commit()

    return {
        "filaments": len(filaments),
        "supplies": len(supplies),
        "products": len(products),
        "printers": len(printers),
        "maintenance": len(maintenance),
        "customers": len(customers),
        "orders": len(orders),
        "budgets": 1,
        "queue_items": len(queue_items),
        "stock_movements": len(movements),
        "product_movements": len(product_movements),
    }


async def seed() -> None:
    async with async_session() as session:
        await _ensure_statuses(session)

        result = await session.execute(select(User).where(User.email == ADMIN_EMAIL))
        admin = result.scalar_one_or_none()
        if admin is not None:
            await session.commit()
            print("Reference data ensured. Demo data already present, skipping.")
            return

        admin = User(
            email=ADMIN_EMAIL,
            name="Admin",
            business_name="Flayer 3D",
            hashed_password=bcrypt.hashpw(
                ADMIN_PASSWORD.encode(), bcrypt.gensalt()
            ).decode(),
            primary_color="#7C3AED",
            currency="ARS",
        )
        session.add(admin)
        await session.flush()

        counts = await _seed_demo_data(session, admin)

    print(f"  Admin: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
    for label, count in counts.items():
        print(f"  {label.replace('_', ' ').capitalize()}: {count}")


async def main() -> None:
    print("Seeding database...")
    try:
        await seed()
        print("Done.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
