from decimal import Decimal, InvalidOperation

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
from app.models import Ingredient, StockMovement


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

        return quantity.quantize(Decimal("0.001"))

    except (InvalidOperation, ValueError, TypeError):
        return None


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

        # Update stock atomically and prevent negative stock.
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