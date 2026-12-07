from io import BytesIO

import pytest
from pypdf import PdfReader
from sqlalchemy import func, select

from backend.models.budget import Budget
from backend.models.order import OrderNote
from backend.services.budget_export_service import budget_pdf_filename, resolve_accent
from tests.factories.budget_factory import BudgetFactory
from tests.factories.customer_factory import CustomerFactory
from tests.factories.product_factory import FixedProductFactory
from tests.factories.order_factory import OrderFactory


def test_quote_notes_saved_trimmed_and_cleared(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="print", work_type="impresion_3d", status="quoting",
    )
    url = f"/api/orders/{order.id}/quote-notes"
    saved = client.patch(url, json={"quote_notes": "  Primera línea\nSegunda línea  "}, headers=auth_headers)
    assert saved.status_code == 200
    assert saved.json()["quote_notes"] == "Primera línea\nSegunda línea"
    cleared = client.patch(url, json={"quote_notes": "  "}, headers=auth_headers)
    assert cleared.status_code == 200
    assert cleared.json()["quote_notes"] is None


def test_payment_agreement_saved_trimmed_and_cleared(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="product", work_type="product", status="new",
    )
    url = f"/api/orders/{order.id}/payment-agreement"
    saved = client.patch(url, json={"payment_agreement": "  25% al confirmar\n75% al entregar  "}, headers=auth_headers)
    assert saved.status_code == 200
    assert saved.json()["payment_agreement"] == "25% al confirmar\n75% al entregar"
    cleared = client.patch(url, json={"payment_agreement": None}, headers=auth_headers)
    assert cleared.status_code == 200
    assert cleared.json()["payment_agreement"] is None

def _pdf_text(response):
    return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(response.content)).pages)


def test_export_print_latest_budget_and_filename(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id,
                                      name="María López-Gómez", phone="555-0199")
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="print", work_type="impresion_3d", status="quoting",
        description="Estatua", needs_3d_printing=True, total=None,
    )
    older = BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                                 version=1, final_price=12000, currency="ARS")
    latest = BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                                  version=2, final_price=21855, currency="ARS", extra_costs=1855)
    test_user.business_name = "Mate Diseños"
    test_user.primary_color = "#7C3AED"
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == 'attachment; filename="Presupuesto_Mate_Disenos_Maria_Lopez_Gomez_v2.pdf"'
    assert response.content.startswith(b"%PDF-")
    content = _pdf_text(response)
    for text in ("PRESUPUESTO", "Mate Diseños", test_user.email, "María López-Gómez", "555-0199", "Estatua", "21.855", "Cliente:", "Impresión 3D"):
        assert text in content
    assert "Pagado" not in content and "Pendiente" not in content
    assert "Presupuesto del pedido" in content
    assert "Cantidad" not in content and "Subtotal" not in content
    for text in ("Descripción", "Servicio", "Entrega", "Presupuesto N°: 2", "Fecha:"):
        assert text in content
    for label in ("Filamentos", "Costos Operativos", "Costos Post-procesado"):
        assert label in content
    stream = b"\n".join(page.get_contents().get_data() for page in PdfReader(BytesIO(response.content)).pages)
    assert b".486275 .227451 .929412 rg" in stream
    assert b"1 1 1 rg" in stream
    assert latest.version == 2 and older.version == 1


def test_export_latest_print_budget_formats_usd(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id, name="Dante")
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="print", work_type="impresion_3d", status="quoting",
        description="Prototipo", needs_3d_printing=True,
    )
    BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                         version=1, final_price=21000, currency="USD")
    BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                         version=2, final_price=21855, currency="USD")
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    assert "USD 21,855.00" in _pdf_text(response)
    assert response.headers["content-disposition"].endswith("Dante_v2.pdf\"")


def test_export_print_receipt_preserves_posted_description(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="print", work_type="impresion_3d", status="quoting",
        description="Tres llaveros <rojos>\nDos soportes & una base",
        needs_3d_printing=True, needs_3d_modelling=True,
        type_of_delivery="Delivery",
        delivery_embalaje=400, delivery_precio_envio=1300,
    )
    BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                         version=1, final_price=12500, extra_costs=500,
                         notes="PRIVATE_BUDGET", filament_items=[{"cost": 999}])
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    content = _pdf_text(response)
    assert "Presupuesto del pedido" in content
    for text in ("Tres llaveros <rojos>", "Dos soportes & una base", "Impresión 3D",
                 "Modelado 3D", "Delivery", "Costos Operativos", "$ 550",
                 "Costos Post-procesado", "Notas del presupuesto", "PRIVATE_BUDGET"):
        assert text in content
    assert content.index("Tres llaveros") < content.index("Dos soportes")
    assert content.index("Costos Post-procesado") < content.index("Total de envío $ 1.700")
    assert content.index("Total de envío $ 1.700") < content.index("TOTAL $ 14.200")
    assert "Embalaje" not in content and "Precio de envío" not in content
    for label in ("Cantidad", "Precio unitario", "Costos extra", "Margen multiplicador"):
        assert label not in content
    stream = b"\n".join(page.get_contents().get_data() for page in PdfReader(BytesIO(response.content)).pages)
    assert any(line.count(b" l") > 20 for line in stream.splitlines())


def test_export_print_itemized_costs_use_latest_budget_currency_and_saved_total(
    client, auth_headers, db_session, test_user
):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="print", work_type="impresion_3d", status="quoting",
        description="Prototipos", needs_3d_printing=True, payment_currency="ARS",
        quote_notes="Additional A\nAdditional B", payment_agreement="50% al confirmar",
    )
    BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                         version=1, currency="ARS", final_price=1,
                         filament_items=[{"product_name": "ANTIGUO", "grams": 1, "cost": 1}],
                         notes="NOTA ANTIGUA")
    BudgetFactory.create(
        session=db_session, order_id=order.id, user_id=test_user.id,
        version=2, currency="USD", final_price=999, manual_price=999,
        filament_items=[
            {"product_name": "PLA Azul", "sku": "AZ-1", "grams": 25, "cost": 100},
            {"product_name": "   ", "sku": "PETG-2", "grams": 10, "cost": 50},
            {"grams": 5, "cost": 0},
        ],
        hours=1, minutes=0, electricity_price_kwh=100,
        power_watts=1000, lifespan_hours=100, spare_parts_cost=1000,
        error_margin_percent=10, extra_costs=20,
        assembly_cost=30, sanding_cost=40, painting_cost=50,
        notes="Nota nueva <cliente>\nSegunda línea & más",
    )
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    content = _pdf_text(response)
    for text in (
        "Presupuesto N°: 2", "PLA Azul", "25 g", "USD 100.00", "PETG-2", "10 g",
        "USD 50.00", "Filamento 3", "5 g", "Filamentos", "USD 150.00",
            "Costos Operativos USD 156.00", "Costos Post-procesado USD 120.00", "TOTAL USD 999.00",
        "Notas del presupuesto", "Nota nueva <cliente>", "Segunda línea & más",
    ):
        assert text in content
    for detail_label in ("Electricidad", "Amortización", "Margen de error", "Insumos",
                         "Ensamble", "Lijado", "Pintura/barniz"):
        assert detail_label not in content
    assert "USD 26.00" not in content
    assert "ANTIGUO" not in content and "NOTA ANTIGUA" not in content
    assert "Costos extra" not in content and "Insumos" not in content
    assert "Manual" not in content and "Margen multiplicador" not in content
    assert "$ 999" not in content and "Pagado" not in content
    pages = [page.extract_text() or "" for page in PdfReader(BytesIO(response.content)).pages]
    assert any("Notas del presupuesto" in page and "Nota nueva <cliente>" in page for page in pages)
    assert any("Notas adicionales" in page and "Additional A" in page for page in pages)
    assert any("Condiciones de pago" in page and "50% al confirmar" in page for page in pages)


@pytest.mark.parametrize(("manual_cost", "grams"), [(0, None), (75, 12.5)])
def test_export_print_manual_filament_ignores_stale_items(
    client, auth_headers, db_session, test_user, manual_cost, grams
):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(session=db_session, user_id=test_user.id, customer_id=customer.id,
                                order_category="print", work_type="impresion_3d", status="quoting")
    BudgetFactory.create(
        session=db_session, order_id=order.id, user_id=test_user.id,
        version=1, currency="USD", final_price=222,
        manual_filament_cost=manual_cost, manual_grams=grams,
        filament_items=[{"product_name": "STALE", "grams": 999, "cost": 999}],
    )
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    content = _pdf_text(response)
    assert "Costo manual de filamento" in content
    assert f"USD {manual_cost:.2f}" in content
    assert "Filamentos" in content and "STALE" not in content
    assert ("12.5 g" in content) == (grams is not None)
    for label in ("Electricidad", "Amortización", "Margen de error", "Insumos",
                  "Ensamble", "Lijado", "Pintura/barniz"):
        assert label not in content
    for label in ("Costos Operativos", "Costos Post-procesado"):
        assert label in content
    assert "USD 0.00" in content
    assert "TOTAL USD 222.00" in content


def test_export_print_empty_filaments_and_independent_notes(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(session=db_session, user_id=test_user.id, customer_id=customer.id,
                                order_category="print", work_type="impresion_3d", status="quoting",
                                quote_notes="Additional A\nAdditional B")
    budget = BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                                  version=1, currency="USD", final_price=400,
                                  filament_items=[], notes="  ")
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    content = _pdf_text(response)
    assert "Filamentos USD 0.00" in content
    assert "Notas del presupuesto" not in content
    assert "Notas adicionales" in content and "Additional A" in content and "Additional B" in content
    budget.notes = "Budget A\nBudget B"
    order.quote_notes = "  "
    db_session.flush()
    second = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    second_text = _pdf_text(second)
    assert "Notas del presupuesto" in second_text and "Budget A" in second_text and "Budget B" in second_text
    assert "Notas adicionales" not in second_text


def test_export_product_without_budget_and_rejects_empty(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(session=db_session, user_id=test_user.id, customer_id=customer.id,
                                order_category="product", work_type="product", status="new",
        line_items=[{"name": "Taza", "quantity": 2, "unit_price": 2500},
                    {"name": "Plato", "quantity": 1, "unit_price": 1000}],
        total=6000, payment_currency="ARS")
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    assert response.headers["content-disposition"].endswith("_v1.pdf\"")
    content = _pdf_text(response)
    assert "Taza" in content and "5.000" in content
    assert "Descripción" in content and "Cantidad" in content
    assert "Precio unitario" in content and "Total" in content
    assert "Plato" in content and "1.000" in content and "6.000" in content
    assert "Presupuesto N" not in content
    stream = b"\n".join(page.get_contents().get_data() for page in PdfReader(BytesIO(response.content)).pages)
    assert b".4 w" in stream
    order.line_items = None
    order.fixed_product_id = None
    db_session.flush()
    rejected = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert rejected.status_code == 422


def test_export_product_fixed_product_fallback(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    product = FixedProductFactory.create(session=db_session, user_id=test_user.id, name="Vaso", price=5000)
    order = OrderFactory.create(session=db_session, user_id=test_user.id, customer_id=customer.id,
                                order_category="product", work_type="product", status="new",
                                description="Producto fijo", fixed_product_id=product.id,
                                line_items=None, total=5000)
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    content = _pdf_text(response)
    assert "Vaso" in content and "5.000" in content


def test_export_notes_and_payment_agreement_are_public_order_text(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    product_order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="product", work_type="product", status="new",
        line_items=[{"name": "Kit", "quantity": 1, "unit_price": 100}], total=100,
        quote_notes="Primera línea\nSegunda línea", payment_agreement="25% al confirmar\n75% al entregar",
    )
    print_order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="print", work_type="impresion_3d", status="quoting",
        description="Servicio", needs_3d_printing=True,
        quote_notes="Primera línea\nSegunda línea", payment_agreement="25% al confirmar\n75% al entregar",
    )
    budgets = [
        BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                             version=1, final_price=100, notes="INTERNAL_BUDGET_NOTE",
                             filament_items=[{"cost": 7}], extra_costs=12,
                             assembly_cost=3, sanding_cost=4, painting_cost=5)
        for order in (product_order, print_order)
    ]
    db_session.add_all([
        OrderNote(order_id=product_order.id, content="INTERNAL_ORDER_NOTE"),
        OrderNote(order_id=print_order.id, content="INTERNAL_ORDER_NOTE"),
    ])
    for order in (product_order, print_order):
        response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
        assert response.status_code == 200
        content = _pdf_text(response)
        assert "TOTAL" in content
        if order.order_category == "print":
            assert content.index("TOTAL") < content.index("Notas adicionales")
            assert content.index("Notas adicionales") < content.index("Condiciones de pago")
            assert "Primera línea" in content and "Segunda línea" in content
        else:
            assert "Notas adicionales" not in content
            assert "Primera línea" not in content and "Segunda línea" not in content
            assert all(label not in content for label in ("Filamentos", "Costos Operativos", "Costos Post-procesado"))
            assert "Costos extra" in content
        assert "25% al confirmar" in content and "75% al entregar" in content
        assert ("INTERNAL_BUDGET_NOTE" in content) == (order.order_category == "print")
        assert "INTERNAL_ORDER_NOTE" not in content
    assert all(budget.version == 1 for budget in budgets)


def test_export_blank_notes_are_omitted_for_both_categories(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    product = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="product", work_type="product", status="new", quote_notes="  ",
        line_items=[{"name": "Kit", "quantity": 1, "unit_price": 100}], total=100,
    )
    print_order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="print", work_type="impresion_3d", status="quoting", quote_notes=None,
        description="Servicio", needs_3d_printing=True,
    )
    BudgetFactory.create(session=db_session, order_id=print_order.id, user_id=test_user.id,
                         version=1, final_price=500)
    for order in (product, print_order):
        response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
        assert response.status_code == 200
        assert "Notas adicionales" not in _pdf_text(response)
        assert "Condiciones de pago" not in _pdf_text(response)


def test_export_uses_saved_product_payment_currency(client, auth_headers, db_session, test_user):
    test_user.currency = "ARS"
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="product", work_type="product", status="new", payment_currency="USD",
        line_items=[{"name": "Kit", "quantity": 1, "unit_price": 100}], total=100,
    )
    BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                         version=1, currency="ARS", final_price=999)
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    assert "USD 100.00" in _pdf_text(response)


def test_export_read_only_preserves_order_budget_and_count(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="print", work_type="impresion_3d", status="quoting",
        description="Figura", needs_3d_printing=True,
    )
    budget = BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                                  version=1, final_price=800, extra_costs=30)
    snapshot = (order.status, budget.final_price, budget.updated_at,
                db_session.execute(select(func.count(Budget.id)).where(Budget.order_id == order.id)).scalar_one())
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    db_session.refresh(order)
    db_session.refresh(budget)
    after = (order.status, budget.final_price, budget.updated_at,
             db_session.execute(select(func.count(Budget.id)).where(Budget.order_id == order.id)).scalar_one())
    assert after == snapshot


def test_export_status_and_budget_matrix(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    product = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="product", work_type="impresion_3d", status="new",
        line_items=[{"name": "Producto", "quantity": 1, "unit_price": 100}], total=100,
    )
    print_order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="print", work_type="product", status="quoting",
        description="Servicio", needs_3d_modelling=True,
    )
    no_budget = client.get(f"/api/orders/{print_order.id}/budget/export", headers=auth_headers)
    assert no_budget.status_code == 404
    assert no_budget.json()["detail"] == "No budget found for this order"
    BudgetFactory.create(session=db_session, order_id=print_order.id, user_id=test_user.id,
                         version=1, final_price=300)
    product_response = client.get(f"/api/orders/{product.id}/budget/export", headers=auth_headers)
    print_response = client.get(f"/api/orders/{print_order.id}/budget/export", headers=auth_headers)
    assert product_response.status_code == 200 and print_response.status_code == 200
    product_text = _pdf_text(product_response)
    print_text = _pdf_text(print_response)
    assert all(label in product_text for label in ("Descripción", "Cantidad", "Precio unitario", "Total"))
    assert all(label in print_text for label in ("Presupuesto del pedido", "Descripción", "Servicio", "Entrega"))
    assert "Cantidad" not in print_text and "Precio unitario" not in print_text
    assert "Servicio" not in product_text and "Entrega" not in product_text
    product.status = "quoting"
    print_order.status = "new"
    db_session.flush()
    assert client.get(f"/api/orders/{product.id}/budget/export", headers=auth_headers).status_code == 409
    assert client.get(f"/api/orders/{print_order.id}/budget/export", headers=auth_headers).status_code == 409


@pytest.mark.parametrize("category", ["product", "print"])
def test_export_omits_payment_progress_but_keeps_agreement(
    client, auth_headers, db_session, test_user, category
):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category=category, work_type="product" if category == "product" else "impresion_3d",
        status="new" if category == "product" else "quoting",
        description="Servicio", needs_3d_printing=category == "print",
        line_items=[{"name": "Producto", "quantity": 1, "unit_price": 100}] if category == "product" else None,
        total=100 if category == "product" else None,
        paid_amount=40, payment_currency="ARS",
        payment_agreement="25% al confirmar",
    )
    if category == "print":
        BudgetFactory.create(session=db_session, order_id=order.id, user_id=test_user.id,
                             version=1, final_price=80, currency="ARS")
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    content = _pdf_text(response)
    assert "Condiciones de pago" in content and "25% al confirmar" in content
    assert "Pagado:" not in content and "Pendiente:" not in content
    assert "Importe pagado" not in content
    for paid_amount in (0, 100 if category == "product" else 80):
        order.paid_amount = paid_amount
        db_session.flush()
        changed = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
        assert changed.status_code == 200
        text = _pdf_text(changed)
        assert "Condiciones de pago" in text and "25% al confirmar" in text
        assert "Pagado:" not in text and "Pendiente:" not in text
        assert "Importe pagado" not in text


def test_export_omits_unavailable_payment_progress_but_keeps_agreement(
    client, auth_headers, db_session, test_user
):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="product", work_type="product", status="new",
        line_items=[{"name": "Producto", "quantity": 1, "unit_price": 100}],
        total=None, paid_amount=0, payment_agreement="Al entregar",
    )
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    assert response.status_code == 200
    content = _pdf_text(response)
    assert "Condiciones de pago" in content and "Al entregar" in content
    assert "Pagado:" not in content and "Pendiente:" not in content


def test_export_hides_blank_phone_and_foreign_order(client, auth_headers, db_session, test_user, admin_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id, phone=" ")
    order = OrderFactory.create(
        session=db_session, user_id=test_user.id, customer_id=customer.id,
        order_category="product", work_type="product", status="new",
        line_items=[{"name": "Print", "quantity": 1, "unit_price": 100}], total=100,
    )
    response = client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers)
    content = _pdf_text(response)
    assert "Teléfono:" not in content and "None" not in content and "null" not in content
    other_headers = {"Authorization": auth_headers["Authorization"]}
    other = OrderFactory.create(
        session=db_session, user_id=admin_user.id, customer_id=CustomerFactory.create(
            session=db_session, user_id=admin_user.id
        ).id, order_category="product", work_type="product", status="new",
        line_items=[{"name": "Secret", "quantity": 1, "unit_price": 999}], total=999,
    )
    assert client.get(f"/api/orders/{other.id}/budget/export", headers=other_headers).status_code == 404


def test_quote_text_rejects_long_and_foreign_updates(client, auth_headers, db_session, test_user, admin_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(session=db_session, user_id=test_user.id, customer_id=customer.id,
                                order_category="print", work_type="impresion_3d", status="quoting")
    endpoint = f"/api/orders/{order.id}/quote-notes"
    assert client.patch(endpoint, json={"quote_notes": "x" * 2001}, headers=auth_headers).status_code == 422
    product = OrderFactory.create(session=db_session, user_id=test_user.id, customer_id=customer.id,
                                  order_category="product", work_type="product", status="new",
                                  quote_notes="legacy")
    product_endpoint = f"/api/orders/{product.id}/quote-notes"
    assert client.patch(product_endpoint, json={"quote_notes": "overwrite"}, headers=auth_headers).status_code == 409
    db_session.refresh(product)
    assert product.quote_notes == "legacy"
    foreign_customer = CustomerFactory.create(session=db_session, user_id=admin_user.id)
    foreign_order = OrderFactory.create(session=db_session, user_id=admin_user.id,
                                       customer_id=foreign_customer.id, order_category="product",
                                       work_type="product", status="new")
    assert client.patch(f"/api/orders/{foreign_order.id}/quote-notes",
                        json={"quote_notes": "x"}, headers=auth_headers).status_code == 404
    foreign_order.payment_agreement = "Keep tenant-specific agreement"
    db_session.flush()
    foreign_agreement_response = client.patch(
        f"/api/orders/{foreign_order.id}/payment-agreement",
        json={"payment_agreement": "attempted change"}, headers=auth_headers,
    )
    assert foreign_agreement_response.status_code == 404
    db_session.refresh(foreign_order)
    assert foreign_order.payment_agreement == "Keep tenant-specific agreement"
    agreement = f"/api/orders/{order.id}/payment-agreement"
    assert client.patch(agreement, json={"payment_agreement": "x" * 1001}, headers=auth_headers).status_code == 422


def test_export_gates_status_auth_and_format(client, auth_headers, db_session, test_user):
    customer = CustomerFactory.create(session=db_session, user_id=test_user.id)
    order = OrderFactory.create(session=db_session, user_id=test_user.id, customer_id=customer.id,
                                order_category="product", work_type="product", status="ready",
                                line_items=[{"name": "Taza", "quantity": 1, "unit_price": 10}], total=10)
    assert client.get(f"/api/orders/{order.id}/budget/export", headers=auth_headers).status_code == 409
    order.status = "new"
    db_session.flush()
    assert client.get(f"/api/orders/{order.id}/budget/export?format=csv", headers=auth_headers).status_code == 422
    assert client.get(f"/api/orders/{order.id}/budget/export").status_code == 401


@pytest.mark.parametrize(("value", "expected"), [
    ("#e4572e", "#E4572E"), ("#7C3AED", "#7C3AED"), (None, "#E66B2E"),
    ("red", "#E66B2E"), ("#12345", "#E66B2E"),
])
def test_resolve_accent(value, expected):
    assert resolve_accent(value) == expected


def test_filename_slug_contract():
    assert budget_pdf_filename("Mate Diseños", "María  López-Gómez", 1) == "Presupuesto_Mate_Disenos_Maria_Lopez_Gomez_v1.pdf"
    assert budget_pdf_filename(" ", "///", 3) == "Presupuesto_Flayer_Cliente_v3.pdf"
