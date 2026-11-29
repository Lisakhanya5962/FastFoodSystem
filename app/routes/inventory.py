from decimal import Decimal, InvalidOperation
import re
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort,
    current_app
)
from flask_login import login_required, current_user
from sqlalchemy import select, func, update
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    Ingredient,
    StockMovement,
    Supplier,
    StockPurchase,
    PurchaseItem,
)


inventory_bp = Blueprint(
    "inventory",
    __name__,
    url_prefix="/inventory"
)


# ---------------------------------------------------------
# ADMINISTRATOR PERMISSION
# ---------------------------------------------------------

def admin_access_required():
    if current_user.role != "ADMIN":
        abort(403)


# ---------------------------------------------------------
# QUANTITY VALIDATION
# ---------------------------------------------------------

def validate_quantity(value, allow_zero=True):
    try:
        value = str(value).strip()

        # Prevent unnecessarily large input strings.
        if not value or len(value) > 32:
            return None

        # Accept ordinary decimal notation only.
        if not re.fullmatch(
            r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)",
            value
        ):
            return None

        quantity = Decimal(value)

        if not quantity.is_finite():
            return None

        if allow_zero:
            if quantity < 0:
                return None
        else:
            if quantity <= 0:
                return None

        if quantity > Decimal("999999999.999"):
            return None

        if quantity.as_tuple().exponent < -3:
            return None

        return quantity.quantize(
            Decimal("0.001")
        )

    except (InvalidOperation, ValueError, TypeError):
        return None


    # ---------------------------------------------------------
# SUPPLIER CONTACT VALIDATION
# ---------------------------------------------------------

def validate_supplier_email(email):
    if not email:
        return True

    if len(email) > 120:
        return False

    return bool(
        re.fullmatch(
            r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
            r"@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
            r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+",
            email
        )
    )


def validate_supplier_phone(phone):
    if not phone:
        return True

    phone = str(phone).strip()

    if not phone:
        return True

    if len(phone) > 30:
        return False

    # Allow an optional leading +, digits, spaces,
    # hyphens and properly formatted parentheses.
    if not re.fullmatch(
        r"\+?(?:\d+|\(\d+\))(?:[ -]?(?:\d+|\(\d+\)))*",
        phone
    ):
        return False

    digits = re.sub(r"\D", "", phone)

    return 7 <= len(digits) <= 15
# ---------------------------------------------------------
# INVENTORY DASHBOARD
# ---------------------------------------------------------

@inventory_bp.route("/")
@login_required
def index():
    admin_access_required()

    total_ingredients = Ingredient.query.filter_by(
        is_active=True
    ).count()

    low_stock_ingredients = Ingredient.query.filter(
        Ingredient.is_active.is_(True),
        Ingredient.quantity_on_hand > 0,
        Ingredient.quantity_on_hand <= Ingredient.reorder_level
    ).order_by(
        Ingredient.name.asc()
    ).all()

    out_of_stock_ingredients = Ingredient.query.filter(
        Ingredient.is_active.is_(True),
        Ingredient.quantity_on_hand <= 0
    ).order_by(
        Ingredient.name.asc()
    ).all()

    recent_movements = StockMovement.query.order_by(
        StockMovement.created_at.desc()
    ).limit(10).all()

    return render_template(
        "inventory/index.html",
        total_ingredients=total_ingredients,
        low_stock_ingredients=low_stock_ingredients,
        out_of_stock_ingredients=out_of_stock_ingredients,
        recent_movements=recent_movements
    )


# ---------------------------------------------------------
# INGREDIENT LIST AND SEARCH
# ---------------------------------------------------------

@inventory_bp.route("/ingredients")
@login_required
def ingredients():
    admin_access_required()

    search = request.args.get(
        "search", ""
    ).strip()

    status = request.args.get(
        "status", "active"
    ).strip()

    query = select(Ingredient)

    if search:
        query = query.where(
            Ingredient.name.ilike(f"%{search}%")
        )

    if status == "active":
        query = query.where(
            Ingredient.is_active.is_(True)
        )

    elif status == "inactive":
        query = query.where(
            Ingredient.is_active.is_(False)
        )

    elif status != "all":
        abort(400)

    ingredient_list = db.session.scalars(
        query.order_by(Ingredient.name.asc())
    ).all()

    return render_template(
        "inventory/ingredients.html",
        ingredients=ingredient_list,
        search=search,
        status=status
    )


# ---------------------------------------------------------
# ADD INGREDIENT
# ---------------------------------------------------------

@inventory_bp.route(
    "/ingredients/add",
    methods=["GET", "POST"]
)
@login_required
def add_ingredient():
    admin_access_required()

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

        unit = request.form.get(
            "unit", ""
        ).strip()

        reorder_level_input = request.form.get(
            "reorder_level", ""
        ).strip()

        if not name or len(name) > 120:
            flash(
                "Enter an ingredient name (maximum 120 characters).",
                "danger"
            )
            return redirect(url_for("inventory.add_ingredient"))

        if not unit or len(unit) > 30:
            flash(
                "Enter a valid unit (maximum 30 characters).",
                "danger"
            )
            return redirect(url_for("inventory.add_ingredient"))

        existing = db.session.scalar(
            select(Ingredient).where(
                func.lower(Ingredient.name) == name.lower()
            )
        )

        if existing:
            flash(
                "An ingredient with this name already exists.",
                "warning"
            )
            return redirect(url_for("inventory.add_ingredient"))

        reorder_level = validate_quantity(
            reorder_level_input
        )

        if reorder_level is None:
            flash(
                "Enter a valid reorder level (zero or greater, maximum 3 decimal places).",
                "danger"
            )
            return redirect(url_for("inventory.add_ingredient"))

        ingredient = Ingredient(
            name=name,
            unit=unit,
            quantity_on_hand=Decimal("0.000"),
            reorder_level=reorder_level,
            is_active=True
        )

        try:
            db.session.add(ingredient)
            db.session.commit()

        except SQLAlchemyError:
            db.session.rollback()

            current_app.logger.exception(
                "Could not create ingredient."
            )

            flash(
                "The ingredient could not be added.",
                "danger"
            )

            return redirect(url_for("inventory.add_ingredient"))

        flash(
            "Ingredient added successfully. Record an opening stock movement when adding its initial quantity.",
            "success"
        )

        return redirect(url_for("inventory.ingredients"))

    return render_template(
        "inventory/add_ingredient.html"
    )


# ---------------------------------------------------------
# EDIT INGREDIENT
# ---------------------------------------------------------

@inventory_bp.route(
    "/ingredients/<int:ingredient_id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_ingredient(ingredient_id):
    admin_access_required()

    ingredient = db.session.get(
        Ingredient,
        ingredient_id
    )

    if not ingredient:
        abort(404)

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

        unit = request.form.get(
            "unit", ""
        ).strip()

        reorder_level_input = request.form.get(
            "reorder_level", ""
        ).strip()

        if not name or len(name) > 120:
            flash(
                "Enter an ingredient name (maximum 120 characters).",
                "danger"
            )
            return redirect(
                url_for(
                    "inventory.edit_ingredient",
                    ingredient_id=ingredient.id
                )
            )

        if not unit or len(unit) > 30:
            flash(
                "Enter a valid unit (maximum 30 characters).",
                "danger"
            )
            return redirect(
                url_for(
                    "inventory.edit_ingredient",
                    ingredient_id=ingredient.id
                )
            )

        duplicate = db.session.scalar(
            select(Ingredient).where(
                func.lower(Ingredient.name) == name.lower(),
                Ingredient.id != ingredient.id
            )
        )

        if duplicate:
            flash(
                "Another ingredient already uses this name.",
                "warning"
            )
            return redirect(
                url_for(
                    "inventory.edit_ingredient",
                    ingredient_id=ingredient.id
                )
            )

        reorder_level = validate_quantity(
            reorder_level_input
        )

        if reorder_level is None:
            flash(
                "Enter a valid reorder level (zero or greater, maximum 3 decimal places).",
                "danger"
            )
            return redirect(
                url_for(
                    "inventory.edit_ingredient",
                    ingredient_id=ingredient.id
                )
            )

        ingredient.name = name
        ingredient.unit = unit
        ingredient.reorder_level = reorder_level

        try:
            db.session.commit()

        except SQLAlchemyError:
            db.session.rollback()

            current_app.logger.exception(
                "Could not update ingredient."
            )

            flash(
                "The ingredient could not be updated.",
                "danger"
            )

            return redirect(
                url_for(
                    "inventory.edit_ingredient",
                    ingredient_id=ingredient.id
                )
            )

        flash(
            "Ingredient updated successfully.",
            "success"
        )

        return redirect(url_for("inventory.ingredients"))

    return render_template(
        "inventory/edit_ingredient.html",
        ingredient=ingredient
    )


# ---------------------------------------------------------
# ACTIVATE / DEACTIVATE INGREDIENT
# ---------------------------------------------------------

@inventory_bp.route(
    "/ingredients/<int:ingredient_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_ingredient(ingredient_id):
    admin_access_required()

    ingredient = db.session.get(
        Ingredient,
        ingredient_id
    )

    if not ingredient:
        abort(404)

    ingredient.is_active = not ingredient.is_active

    try:
        db.session.commit()

    except SQLAlchemyError:
        db.session.rollback()

        current_app.logger.exception(
            "Could not update ingredient status."
        )

        flash(
            "Ingredient status could not be updated.",
            "danger"
        )

        return redirect(url_for("inventory.ingredients"))

    flash(
        "Ingredient status updated successfully.",
        "success"
    )

    return redirect(url_for("inventory.ingredients"))


# ---------------------------------------------------------
# RECORD STOCK MOVEMENT
# ---------------------------------------------------------

@inventory_bp.route(
    "/movements/new",
    methods=["GET", "POST"]
)
@login_required
def record_stock_movement():
    admin_access_required()

    if request.method == "POST":

        ingredient_id = request.form.get(
            "ingredient_id",
            type=int
        )

        movement_type = request.form.get(
            "movement_type",
            ""
        ).strip().upper()

        quantity_input = request.form.get(
            "quantity",
            ""
        ).strip()

        adjustment_direction = request.form.get(
            "adjustment_direction",
            ""
        ).strip().upper()

        reference = request.form.get(
            "reference",
            ""
        ).strip()

        notes = request.form.get(
            "notes",
            ""
        ).strip()

        # Validate ingredient selection.
        if not ingredient_id:
            flash(
                "Select a valid ingredient.",
                "danger"
            )
            return redirect(
                url_for("inventory.record_stock_movement")
            )

        ingredient = db.session.get(
            Ingredient,
            ingredient_id
        )

        if not ingredient or not ingredient.is_active:
            flash(
                "The selected ingredient is unavailable.",
                "danger"
            )
            return redirect(
                url_for("inventory.record_stock_movement")
            )

        # Validate movement type.
        allowed_types = {
            StockMovement.Type.PURCHASE,
            StockMovement.Type.WASTE,
            StockMovement.Type.ADJUSTMENT
        }

        if movement_type not in allowed_types:
            flash(
                "Select a valid stock movement type.",
                "danger"
            )
            return redirect(
                url_for("inventory.record_stock_movement")
            )

        # Validate positive input quantity.
        quantity = validate_quantity(
            quantity_input,
            allow_zero=False
        )

        if quantity is None:
            flash(
                "Enter a positive quantity with no more than 3 decimal places.",
                "danger"
            )
            return redirect(
                url_for("inventory.record_stock_movement")
            )

        # Validate optional text fields.
        if len(reference) > 100:
            flash(
                "The reference cannot exceed 100 characters.",
                "danger"
            )
            return redirect(
                url_for("inventory.record_stock_movement")
            )

        if len(notes) > 2000:
            flash(
                "Notes cannot exceed 2,000 characters.",
                "danger"
            )
            return redirect(
                url_for("inventory.record_stock_movement")
            )

        # Determine the signed stock change.
        if movement_type == StockMovement.Type.PURCHASE:
            stock_change = quantity

        elif movement_type == StockMovement.Type.WASTE:
            stock_change = -quantity

        else:
            if adjustment_direction == "INCREASE":
                stock_change = quantity

            elif adjustment_direction == "DECREASE":
                stock_change = -quantity

            else:
                flash(
                    "Choose whether the adjustment increases or decreases stock.",
                    "danger"
                )
                return redirect(
                    url_for("inventory.record_stock_movement")
                )

              # Update stock atomically and enforce stock quantity limits.
        stock_update = update(
            Ingredient
        ).where(
            Ingredient.id == ingredient.id,
            Ingredient.is_active.is_(True)
        )

        if stock_change < 0:
            stock_update = stock_update.where(
                Ingredient.quantity_on_hand >= -stock_change
            )
        else:
            stock_update = stock_update.where(
                Ingredient.quantity_on_hand
                <= Decimal("999999999.999") - stock_change
            )

        stock_update = stock_update.values(
            quantity_on_hand=(
                Ingredient.quantity_on_hand + stock_change
            )
        )

        try:
            result = db.session.execute(
                stock_update
            )

            if result.rowcount != 1:
                db.session.rollback()

                flash(
                    "Stock was not changed. The ingredient may be unavailable or there may be insufficient stock.",
                    "danger"
                )

                return redirect(
                    url_for("inventory.record_stock_movement")
                )

            movement = StockMovement(
                ingredient_id=ingredient.id,
                movement_type=movement_type,
                quantity=stock_change,
                reference=reference or None,
                notes=notes or None,
                created_by=current_user.id
            )

            db.session.add(movement)
            db.session.commit()

        except SQLAlchemyError:
            db.session.rollback()

            current_app.logger.exception(
                "Could not record stock movement."
            )

            flash(
                "The stock movement could not be recorded. No stock changes were saved.",
                "danger"
            )

            return redirect(
                url_for("inventory.record_stock_movement")
            )

        flash(
            "Stock movement recorded successfully.",
            "success"
        )

        return redirect(
            url_for("inventory.index")
        )

    available_ingredients = db.session.scalars(
        select(Ingredient)
        .where(Ingredient.is_active.is_(True))
        .order_by(Ingredient.name.asc())
    ).all()

    return render_template(
        "inventory/stock_movement.html",
        ingredients=available_ingredients
    )

# ---------------------------------------------------------
# SUPPLIER MANAGEMENT
# ---------------------------------------------------------

@inventory_bp.route("/suppliers")
@login_required
def suppliers():
    admin_access_required()

    search = request.args.get("search", "").strip()
    status = request.args.get("status", "active").strip()

    query = select(Supplier)

    if search:
        query = query.where(
            Supplier.name.ilike(f"%{search}%")
        )

    if status == "active":
        query = query.where(
            Supplier.is_active.is_(True)
        )
    elif status == "inactive":
        query = query.where(
            Supplier.is_active.is_(False)
        )
    elif status != "all":
        abort(400)

    supplier_list = db.session.scalars(
        query.order_by(Supplier.name.asc())
    ).all()

    return render_template(
        "inventory/suppliers.html",
        suppliers=supplier_list,
        search=search,
        status=status
    )


@inventory_bp.route(
    "/suppliers/add",
    methods=["GET", "POST"]
)
@login_required
def add_supplier():
    admin_access_required()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact_person = request.form.get(
            "contact_person", ""
        ).strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()

        if not name or len(name) > 150:
            flash(
                "Enter a supplier name (maximum 150 characters).",
                "danger"
            )
            return redirect(url_for("inventory.add_supplier"))

        if len(contact_person) > 120:
            flash("Contact person is too long.", "danger")
            return redirect(url_for("inventory.add_supplier"))

        if not validate_supplier_phone(phone):
            flash(
                "Enter a valid phone number using digits, spaces, +, parentheses or hyphens.",
                "danger"
            )
            return redirect(url_for("inventory.add_supplier"))

        if not validate_supplier_email(email):
            flash(
                "Enter a valid email address.",
                "danger"
            )
            return redirect(url_for("inventory.add_supplier"))
        duplicate = db.session.scalar(
            select(Supplier).where(
                func.lower(Supplier.name) == name.lower()
            )
        )

        if duplicate:
            flash(
                "A supplier with this name already exists.",
                "warning"
            )
            return redirect(url_for("inventory.add_supplier"))

        supplier = Supplier(
            name=name,
            contact_person=contact_person or None,
            phone=phone or None,
            email=email or None,
            is_active=True
        )

        try:
            db.session.add(supplier)
            db.session.commit()

        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception(
                "Could not create supplier."
            )
            flash(
                "The supplier could not be added.",
                "danger"
            )
            return redirect(url_for("inventory.add_supplier"))

        flash("Supplier added successfully.", "success")
        return redirect(url_for("inventory.suppliers"))

    return render_template("inventory/add_supplier.html")


@inventory_bp.route(
    "/suppliers/<int:supplier_id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_supplier(supplier_id):
    admin_access_required()

    supplier = db.session.get(Supplier, supplier_id)

    if supplier is None:
        abort(404)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact_person = request.form.get(
            "contact_person", ""
        ).strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()

        if not name or len(name) > 150:
            flash("Enter a valid supplier name.", "danger")
            return redirect(
                url_for(
                    "inventory.edit_supplier",
                    supplier_id=supplier.id
                )
            )

        if len(contact_person) > 120:
            flash("Contact person is too long.", "danger")
            return redirect(
                url_for(
                    "inventory.edit_supplier",
                    supplier_id=supplier.id
                )
            )

        if not validate_supplier_phone(phone):
            flash(
                "Enter a valid phone number using digits, spaces, +, parentheses or hyphens.",
                "danger"
            )
            return redirect(
                url_for(
                    "inventory.edit_supplier",
                    supplier_id=supplier.id
                )
            )

        if not validate_supplier_email(email):
            flash(
                "Enter a valid email address.",
                "danger"
            )
            return redirect(
                url_for(
                    "inventory.edit_supplier",
                    supplier_id=supplier.id
                )
            )
        duplicate = db.session.scalar(
            select(Supplier).where(
                func.lower(Supplier.name) == name.lower(),
                Supplier.id != supplier.id
            )
        )

        if duplicate:
            flash(
                "Another supplier already uses this name.",
                "warning"
            )
            return redirect(
                url_for(
                    "inventory.edit_supplier",
                    supplier_id=supplier.id
                )
            )

        supplier.name = name
        supplier.contact_person = contact_person or None
        supplier.phone = phone or None
        supplier.email = email or None

        try:
            db.session.commit()

        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception(
                "Could not update supplier."
            )
            flash(
                "The supplier could not be updated.",
                "danger"
            )
            return redirect(
                url_for(
                    "inventory.edit_supplier",
                    supplier_id=supplier.id
                )
            )

        flash("Supplier updated successfully.", "success")
        return redirect(url_for("inventory.suppliers"))

    return render_template(
        "inventory/edit_supplier.html",
        supplier=supplier
    )


@inventory_bp.route(
    "/suppliers/<int:supplier_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_supplier(supplier_id):
    admin_access_required()

    supplier = db.session.get(Supplier, supplier_id)

    if supplier is None:
        abort(404)

    supplier.is_active = not supplier.is_active

    try:
        db.session.commit()

    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception(
            "Could not update supplier status."
        )
        flash(
            "Supplier status could not be updated.",
            "danger"
        )
        return redirect(url_for("inventory.suppliers"))

    flash("Supplier status updated successfully.", "success")
    return redirect(url_for("inventory.suppliers"))


# ---------------------------------------------------------
# RECORD STOCK PURCHASE
# ---------------------------------------------------------

@inventory_bp.route(
    "/purchases/new",
    methods=["GET", "POST"]
)
@login_required
def record_purchase():
    admin_access_required()

    if request.method == "POST":

        supplier_id = request.form.get(
            "supplier_id",
            type=int
        )

        invoice_number = request.form.get(
            "invoice_number",
            ""
        ).strip()

        ingredient_ids = request.form.getlist("ingredient_id")
        quantities = request.form.getlist("quantity")
        unit_costs = request.form.getlist("unit_cost")

        # Validate supplier.
        supplier = db.session.get(
            Supplier,
            supplier_id
        ) if supplier_id else None

        if not supplier or not supplier.is_active:
            flash(
                "Select a valid active supplier.",
                "danger"
            )
            return redirect(url_for("inventory.record_purchase"))

        # Validate invoice number.
        if len(invoice_number) > 100:
            flash(
                "Invoice number cannot exceed 100 characters.",
                "danger"
            )
            return redirect(url_for("inventory.record_purchase"))

        # Validate purchase lines.
        if not ingredient_ids:
            flash(
                "Add at least one ingredient to the purchase.",
                "danger"
            )
            return redirect(url_for("inventory.record_purchase"))

        if len(ingredient_ids) > 50:
            flash(
                "A purchase cannot contain more than 50 ingredient lines.",
                "danger"
            )
            return redirect(url_for("inventory.record_purchase"))

        if not (
            len(ingredient_ids) == len(quantities)
            == len(unit_costs)
        ):
            flash(
                "Purchase information is incomplete.",
                "danger"
            )
            return redirect(url_for("inventory.record_purchase"))

        purchase_lines = []
        seen_ingredient_ids = set()
        purchase_total = Decimal("0.00")

        for raw_id, raw_quantity, raw_cost in zip(
            ingredient_ids,
            quantities,
            unit_costs
        ):

            try:
                ingredient_id = int(raw_id)
            except (ValueError, TypeError):
                flash(
                    "Invalid ingredient selection.",
                    "danger"
                )
                return redirect(url_for("inventory.record_purchase"))

            if ingredient_id in seen_ingredient_ids:
                flash(
                    "Each ingredient may only appear once in a purchase.",
                    "danger"
                )
                return redirect(url_for("inventory.record_purchase"))

            seen_ingredient_ids.add(ingredient_id)

            ingredient = db.session.get(
                Ingredient,
                ingredient_id
            )

            if not ingredient or not ingredient.is_active:
                flash(
                    "One or more selected ingredients are unavailable.",
                    "danger"
                )
                return redirect(url_for("inventory.record_purchase"))

            quantity = validate_quantity(
                raw_quantity,
                allow_zero=False
            )

            if quantity is None:
                flash(
                    f"Enter a valid positive quantity for {ingredient.name}.",
                    "danger"
                )
                return redirect(url_for("inventory.record_purchase"))

            # Validate unit cost using Decimal.
            try:
                unit_cost = Decimal(raw_cost)

                if (
                    not unit_cost.is_finite()
                    or unit_cost < 0
                    or unit_cost > Decimal("99999999.99")
                    or unit_cost.as_tuple().exponent < -2
                ):
                    raise InvalidOperation

                unit_cost = unit_cost.quantize(
                    Decimal("0.01")
                )

            except (InvalidOperation, ValueError, TypeError):
                flash(
                    f"Enter a valid unit cost for {ingredient.name} (zero or greater, maximum 2 decimal places).",
                    "danger"
                )
                return redirect(url_for("inventory.record_purchase"))

            line_total = (
                quantity * unit_cost
            ).quantize(Decimal("0.01"))

            purchase_total += line_total

            purchase_lines.append({
                "ingredient": ingredient,
                "quantity": quantity,
                "unit_cost": unit_cost
            })

        # Numeric(10, 2) supports a maximum of 99,999,999.99.
        if purchase_total > Decimal("99999999.99"):
            flash(
                "Purchase total exceeds the maximum permitted amount.",
                "danger"
            )
            return redirect(url_for("inventory.record_purchase"))

        # Save purchase, items, stock increases and movements
        # in one database transaction.
        try:
            purchase = StockPurchase(
                supplier_id=supplier.id,
                invoice_number=invoice_number or None,
                total_amount=purchase_total
            )

            db.session.add(purchase)
            db.session.flush()

            for line in purchase_lines:

                ingredient = line["ingredient"]
                quantity = line["quantity"]
                unit_cost = line["unit_cost"]

                # Prevent stock quantity from exceeding Numeric(12, 3).
                stock_result = db.session.execute(
                    update(Ingredient)
                    .where(
                        Ingredient.id == ingredient.id,
                        Ingredient.is_active.is_(True),
                        Ingredient.quantity_on_hand
                        <= Decimal("999999999.999") - quantity
                    )
                    .values(
                        quantity_on_hand=(
                            Ingredient.quantity_on_hand + quantity
                        )
                    )
                )

                if stock_result.rowcount != 1:
                    raise ValueError(
                        f"Stock quantity could not be updated for {ingredient.name}."
                    )

                purchase_item = PurchaseItem(
                    purchase_id=purchase.id,
                    ingredient_id=ingredient.id,
                    quantity=quantity,
                    unit_cost=unit_cost
                )

                movement = StockMovement(
                    ingredient_id=ingredient.id,
                    movement_type=StockMovement.Type.PURCHASE,
                    quantity=quantity,
                    reference=f"PURCHASE:{purchase.id}",
                    notes=(
                        f"Stock purchased from {supplier.name}. "
                        f"Invoice: {invoice_number or 'Not provided'}"
                    ),
                    created_by=current_user.id
                )

                db.session.add(purchase_item)
                db.session.add(movement)

            db.session.commit()

        except ValueError as error:
            db.session.rollback()

            flash(
                str(error),
                "danger"
            )

            return redirect(url_for("inventory.record_purchase"))

        except SQLAlchemyError:
            db.session.rollback()

            current_app.logger.exception(
                "Could not record stock purchase."
            )

            flash(
                "The purchase could not be recorded. No stock changes were saved.",
                "danger"
            )

            return redirect(url_for("inventory.record_purchase"))

        flash(
            f"Stock purchase recorded successfully. Total: R{purchase_total:.2f}",
            "success"
        )

        return redirect(url_for("inventory.index"))

    # Load active suppliers and ingredients for the form.
    available_suppliers = db.session.scalars(
        select(Supplier)
        .where(Supplier.is_active.is_(True))
        .order_by(Supplier.name.asc())
    ).all()

    available_ingredients = db.session.scalars(
        select(Ingredient)
        .where(Ingredient.is_active.is_(True))
        .order_by(Ingredient.name.asc())
    ).all()

    return render_template(
        "inventory/add_purchase.html",
        suppliers=available_suppliers,
        ingredients=available_ingredients
    )

# ---------------------------------------------------------
# PURCHASE HISTORY
# ---------------------------------------------------------

@inventory_bp.route("/purchases")
@login_required
def purchase_history():
    admin_access_required()

    search = request.args.get("search", "").strip()

    # Validate page number.
    try:
        page = int(request.args.get("page", 1))
    except (ValueError, TypeError):
        page = 1

    page = max(page, 1)

    per_page = 10

    query = (
        select(StockPurchase)
        .join(
            Supplier,
            StockPurchase.supplier_id == Supplier.id,
            isouter=True
        )
    )

    if search:
        query = query.where(
            Supplier.name.ilike(f"%{search}%")
            | StockPurchase.invoice_number.ilike(f"%{search}%")
        )

    # Count matching purchases.
    count_query = (
        select(func.count())
        .select_from(StockPurchase)
        .join(
            Supplier,
            StockPurchase.supplier_id == Supplier.id,
            isouter=True
        )
    )

    if search:
        count_query = count_query.where(
            Supplier.name.ilike(f"%{search}%")
            | StockPurchase.invoice_number.ilike(f"%{search}%")
        )

    total_purchases = db.session.scalar(count_query) or 0

    total_pages = (
        (total_purchases + per_page - 1) // per_page
    )

    # Keep page within the available range.
    if total_pages > 0:
        page = min(page, total_pages)
    else:
        page = 1

    # Fetch only the requested page.
    purchases = db.session.scalars(
        query
        .order_by(
            StockPurchase.purchased_at.desc(),
            StockPurchase.id.desc()
        )
        .limit(per_page)
        .offset((page - 1) * per_page)
    ).all()

    return render_template(
        "inventory/purchases.html",
        purchases=purchases,
        search=search,
        page=page,
        per_page=per_page,
        total_purchases=total_purchases,
        total_pages=total_pages
    )
# ---------------------------------------------------------
# PURCHASE DETAILS
# ---------------------------------------------------------

@inventory_bp.route("/purchases/<int:purchase_id>")
@login_required
def view_purchase(purchase_id):
    admin_access_required()

    purchase = db.session.get(
        StockPurchase,
        purchase_id
    )

    if purchase is None:
        abort(404)

    purchase_items = db.session.scalars(
        select(PurchaseItem)
        .where(
            PurchaseItem.purchase_id == purchase.id
        )
        .order_by(PurchaseItem.id.asc())
    ).all()

    return render_template(
        "inventory/purchase_detail.html",
        purchase=purchase,
        purchase_items=purchase_items
    )
