
import os
import re
import uuid
from decimal import Decimal, InvalidOperation

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    current_app
)
from flask_login import login_required, current_user
from sqlalchemy import select, func, or_
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import Category, Product, Ingredient, Recipe


menu_bp = Blueprint("menu", __name__, url_prefix="/menu")

ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


# ---------------------------------------------------------
# ADMINISTRATOR PERMISSION
# ---------------------------------------------------------

def admin_required():
    if current_user.role != "ADMIN":
        flash(
            "You do not have permission to access menu management.",
            "danger"
        )
        return False

    return True


# ---------------------------------------------------------
# IMAGE VALIDATION
# ---------------------------------------------------------

def validate_image(image):
    """Validate image extension and actual file signature."""

    if not image or not image.filename:
        return None

    original_filename = secure_filename(image.filename)

    if "." not in original_filename:
        return False

    extension = original_filename.rsplit(".", 1)[1].lower()

    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        return False

    image_header = image.stream.read(12)
    image.stream.seek(0)

    if extension in {"jpg", "jpeg"}:
        is_valid = image_header.startswith(b"\xff\xd8\xff")

    elif extension == "png":
        is_valid = image_header.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

    elif extension == "webp":
        is_valid = (
            image_header.startswith(b"RIFF")
            and image_header[8:12] == b"WEBP"
        )

    else:
        is_valid = False

    if not is_valid:
        return False

    return extension


# ---------------------------------------------------------
# IMAGE STORAGE
# ---------------------------------------------------------

def save_product_image(image, extension):
    """Save an image using a unique generated filename."""

    filename = f"{uuid.uuid4().hex}.{extension}"

    upload_folder = os.path.join(
        current_app.static_folder,
        "uploads",
        "products"
    )

    os.makedirs(upload_folder, exist_ok=True)

    image_path = os.path.join(upload_folder, filename)

    image.save(image_path)

    return filename


def delete_product_image(filename):
    """Delete an image safely from the product upload folder."""

    if not filename:
        return

    safe_filename = os.path.basename(filename)

    upload_folder = os.path.join(
        current_app.static_folder,
        "uploads",
        "products"
    )

    image_path = os.path.join(upload_folder, safe_filename)

    if os.path.isfile(image_path):
        os.remove(image_path)


# ---------------------------------------------------------
# PRICE VALIDATION
# ---------------------------------------------------------

def validate_product_price(price_input):
    """Validate and return a product selling price."""

    try:
        price = Decimal(price_input)

    except (ValueError, InvalidOperation, TypeError):
        return None

    if (
        not price.is_finite()
        or price <= Decimal("0")
        or price > Decimal("99999999.99")
        or price.as_tuple().exponent < -2
    ):
        return None

    return price


# ---------------------------------------------------------
# MENU INDEX, SEARCH AND FILTERS
# ---------------------------------------------------------

@menu_bp.route("/")
@login_required
def index():

    if not admin_required():
        return redirect(url_for("dashboard.dashboard"))

    categories = db.session.scalars(
        select(Category).order_by(Category.name)
    ).all()

    search_query = request.args.get(
        "search", ""
    ).strip()

    selected_category = request.args.get(
        "category", ""
    ).strip()

    availability_filter = request.args.get(
        "availability", ""
    ).strip()

    product_query = select(Product)

    if search_query:

        search_pattern = f"%{search_query}%"

        product_query = product_query.where(
            or_(
                Product.name.ilike(search_pattern),
                Product.description.ilike(search_pattern)
            )
        )

    if selected_category.isdigit():

        product_query = product_query.where(
            Product.category_id == int(selected_category)
        )

    if availability_filter == "available":

        product_query = product_query.where(
            Product.is_available.is_(True)
        )

    elif availability_filter == "unavailable":

        product_query = product_query.where(
            Product.is_available.is_(False)
        )

    products = db.session.scalars(
        product_query.order_by(Product.name)
    ).all()

    return render_template(
        "menu/index.html",
        categories=categories,
        products=products,
        search_query=search_query,
        selected_category=selected_category,
        availability_filter=availability_filter
    )


# ---------------------------------------------------------
# ADD FOOD CATEGORY
# ---------------------------------------------------------

@menu_bp.route("/categories/add", methods=["POST"])
@login_required
def add_category():

    if not admin_required():
        return redirect(url_for("dashboard.dashboard"))

    name = request.form.get("name", "").strip()

    description = request.form.get(
        "description", ""
    ).strip()

    if not name:
        flash("Category name is required.", "danger")
        return redirect(url_for("menu.index"))

    existing = db.session.scalar(
        select(Category).where(
            func.lower(Category.name) == name.lower()
        )
    )

    if existing:
        flash("This category already exists.", "warning")
        return redirect(url_for("menu.index"))

    category = Category(
        name=name,
        description=description or None
    )

    try:
        db.session.add(category)
        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Could not create food category."
        )

        flash(
            "The category could not be created.",
            "danger"
        )

        return redirect(url_for("menu.index"))

    flash("Category added successfully.", "success")

    return redirect(url_for("menu.index"))


# ---------------------------------------------------------
# ACTIVATE / DEACTIVATE CATEGORY
# ---------------------------------------------------------

@menu_bp.route(
    "/categories/<int:category_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_category(category_id):

    if not admin_required():
        return redirect(url_for("dashboard.dashboard"))

    category = db.session.get(Category, category_id)

    if not category:
        flash("Category not found.", "danger")
        return redirect(url_for("menu.index"))

    category.is_active = not category.is_active

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Could not update category status."
        )

        flash(
            "Category status could not be updated.",
            "danger"
        )

        return redirect(url_for("menu.index"))

    flash("Category status updated.", "success")

    return redirect(url_for("menu.index"))


# ---------------------------------------------------------
# ADD NEW PRODUCT
# ---------------------------------------------------------

@menu_bp.route("/products/add", methods=["POST"])
@login_required
def add_product():

    if not admin_required():
        return redirect(url_for("dashboard.dashboard"))

    name = request.form.get("name", "").strip()

    description = request.form.get(
        "description", ""
    ).strip()

    category_id_input = request.form.get(
        "category_id", ""
    ).strip()

    price_input = request.form.get(
        "selling_price", ""
    ).strip()

    if not name or not category_id_input or not price_input:
        flash(
            "Product name, category and price are required.",
            "danger"
        )
        return redirect(url_for("menu.index"))

    try:
        category_id = int(category_id_input)

    except ValueError:
        flash("Please select a valid category.", "danger")
        return redirect(url_for("menu.index"))

    price = validate_product_price(price_input)

    if price is None:
        flash(
            "Enter a valid price with no more than two decimal places.",
            "danger"
        )
        return redirect(url_for("menu.index"))

    category = db.session.get(Category, category_id)

    if not category or not category.is_active:
        flash(
            "Please select an active category.",
            "danger"
        )
        return redirect(url_for("menu.index"))

    image = request.files.get("image")
    image_filename = None

    if image and image.filename:

        extension = validate_image(image)

        if not extension:
            flash(
                "Invalid image. Upload a valid JPG, JPEG, PNG or WebP file.",
                "danger"
            )
            return redirect(url_for("menu.index"))

        try:
            image_filename = save_product_image(
                image,
                extension
            )

        except OSError:
            current_app.logger.exception(
                "Could not save the product image."
            )

            flash(
                "The product image could not be saved.",
                "danger"
            )

            return redirect(url_for("menu.index"))

    product = Product(
        name=name,
        description=description or None,
        category_id=category.id,
        selling_price=price,
        image_filename=image_filename,
        is_available=True
    )

    try:
        db.session.add(product)
        db.session.commit()

    except Exception:
        db.session.rollback()

        if image_filename:
            delete_product_image(image_filename)

        current_app.logger.exception(
            "Could not create product."
        )

        flash(
            "The product could not be added.",
            "danger"
        )

        return redirect(url_for("menu.index"))

    flash("Product added successfully.", "success")

    return redirect(url_for("menu.index"))


# ---------------------------------------------------------
# VIEW PRODUCT
# ---------------------------------------------------------

@menu_bp.route(
    "/products/<int:product_id>/view",
    methods=["GET"]
)
@login_required
def view_product(product_id):

    if not admin_required():
        return redirect(url_for("dashboard.dashboard"))

    product = db.session.get(Product, product_id)

    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("menu.index"))

    return render_template(
        "menu/view_product.html",
        product=product
    )


# ---------------------------------------------------------
# EDIT PRODUCT
# ---------------------------------------------------------

@menu_bp.route(
    "/products/<int:product_id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_product(product_id):

    if not admin_required():
        return redirect(url_for("dashboard.dashboard"))

    product = db.session.get(Product, product_id)

    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("menu.index"))

    categories = db.session.scalars(
        select(Category).order_by(Category.name)
    ).all()

    if request.method == "POST":

        name = request.form.get("name", "").strip()

        description = request.form.get(
            "description", ""
        ).strip()

        category_id_input = request.form.get(
            "category_id", ""
        ).strip()

        price_input = request.form.get(
            "selling_price", ""
        ).strip()

        if not name or not category_id_input or not price_input:
            flash(
                "Product name, category and price are required.",
                "danger"
            )
            return redirect(
                url_for(
                    "menu.edit_product",
                    product_id=product.id
                )
            )

        try:
            category_id = int(category_id_input)

        except ValueError:
            flash(
                "Please select a valid category.",
                "danger"
            )
            return redirect(
                url_for(
                    "menu.edit_product",
                    product_id=product.id
                )
            )

        price = validate_product_price(price_input)

        if price is None:
            flash(
                "Enter a valid price with no more than two decimal places.",
                "danger"
            )
            return redirect(
                url_for(
                    "menu.edit_product",
                    product_id=product.id
                )
            )

        category = db.session.get(Category, category_id)

        if not category:
            flash(
                "Selected category was not found.",
                "danger"
            )
            return redirect(
                url_for(
                    "menu.edit_product",
                    product_id=product.id
                )
            )

        if (
            not category.is_active
            and category.id != product.category_id
        ):
            flash(
                "You cannot move a product into an inactive category.",
                "danger"
            )
            return redirect(
                url_for(
                    "menu.edit_product",
                    product_id=product.id
                )
            )

        old_image_filename = product.image_filename
        new_image_filename = None

        image = request.files.get("image")

        if image and image.filename:

            extension = validate_image(image)

            if not extension:
                flash(
                    "Invalid image. Upload a valid JPG, JPEG, PNG or WebP file.",
                    "danger"
                )
                return redirect(
                    url_for(
                        "menu.edit_product",
                        product_id=product.id
                    )
                )

            try:
                new_image_filename = save_product_image(
                    image,
                    extension
                )

            except OSError:
                current_app.logger.exception(
                    "Could not save the replacement product image."
                )

                flash(
                    "The replacement image could not be saved.",
                    "danger"
                )

                return redirect(
                    url_for(
                        "menu.edit_product",
                        product_id=product.id
                    )
                )

        product.name = name
        product.description = description or None
        product.category_id = category.id
        product.selling_price = price

        if new_image_filename:
            product.image_filename = new_image_filename

        try:
            db.session.commit()

        except Exception:
            db.session.rollback()

            if new_image_filename:
                delete_product_image(new_image_filename)

            current_app.logger.exception(
                "Could not update product."
            )

            flash(
                "The product could not be updated.",
                "danger"
            )

            return redirect(
                url_for(
                    "menu.edit_product",
                    product_id=product.id
                )
            )

        if new_image_filename and old_image_filename:
            try:
                delete_product_image(old_image_filename)

            except OSError:
                current_app.logger.exception(
                    "Could not delete the previous product image."
                )

        flash("Product updated successfully.", "success")

        return redirect(url_for("menu.index"))

    return render_template(
        "menu/edit_product.html",
        product=product,
        categories=categories
    )


# ---------------------------------------------------------
# ENABLE / DISABLE PRODUCT AVAILABILITY
# ---------------------------------------------------------

@menu_bp.route(
    "/products/<int:product_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_product(product_id):

    if not admin_required():
        return redirect(url_for("dashboard.dashboard"))

    product = db.session.get(Product, product_id)

    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("menu.index"))

    product.is_available = not product.is_available

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Could not update product availability."
        )

        flash(
            "Product availability could not be updated.",
            "danger"
        )

        return redirect(url_for("menu.index"))

    flash("Product availability updated.", "success")

    return redirect(url_for("menu.index"))


# ---------------------------------------------------------
# MANAGE PRODUCT RECIPE
# ---------------------------------------------------------

@menu_bp.route(
    "/products/<int:product_id>/recipe",
    methods=["GET", "POST"]
)
@login_required
def manage_recipe(product_id):

    if not admin_required():
        return redirect(url_for("dashboard.dashboard"))

    product = db.session.get(Product, product_id)

    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("menu.index"))

    if request.method == "POST":

        # -----------------------------------------
        # VALIDATE BATCH YIELD
        # -----------------------------------------

        batch_yield_input = str(
            request.form.get("recipe_batch_yield", "")
        ).strip()

        if (
            not batch_yield_input
            or len(batch_yield_input) > 9
            or not re.fullmatch(r"[1-9]\d*", batch_yield_input)
        ):
            flash(
                "Batch yield must be a positive whole number.",
                "danger"
            )
            return redirect(
                url_for("menu.manage_recipe", product_id=product.id)
            )

        batch_yield = int(batch_yield_input)

        # -----------------------------------------
        # READ RECIPE INGREDIENTS
        # -----------------------------------------

        ingredient_ids = request.form.getlist("ingredient_id")
        quantities = request.form.getlist("quantity_required")

        if len(ingredient_ids) != len(quantities):
            flash(
                "Invalid recipe submission.",
                "danger"
            )
            return redirect(
                url_for("menu.manage_recipe", product_id=product.id)
            )

        if len(ingredient_ids) > 100:
            flash(
                "A recipe cannot contain more than 100 ingredients.",
                "danger"
            )
            return redirect(
                url_for("menu.manage_recipe", product_id=product.id)
            )

        submitted_recipe = {}

        # -----------------------------------------
        # VALIDATE EACH INGREDIENT
        # -----------------------------------------

        for ingredient_id_input, quantity_input in zip(
            ingredient_ids,
            quantities
        ):

            try:
                ingredient_id = int(ingredient_id_input)

            except (ValueError, TypeError):
                flash(
                    "Invalid ingredient selected.",
                    "danger"
                )
                return redirect(
                    url_for("menu.manage_recipe", product_id=product.id)
                )

            quantity_text = str(quantity_input).strip()

            if (
                not quantity_text
                or len(quantity_text) > 32
                or not re.fullmatch(
                    r"(?:\d+(?:\.\d*)?|\.\d+)",
                    quantity_text
                )
            ):
                flash(
                    "Enter a valid ingredient quantity.",
                    "danger"
                )
                return redirect(
                    url_for("menu.manage_recipe", product_id=product.id)
                )

            try:
                quantity = Decimal(quantity_text)

            except InvalidOperation:
                quantity = None

            if (
                quantity is None
                or not quantity.is_finite()
                or quantity <= 0
                or quantity > Decimal("999999999.999")
                or quantity.as_tuple().exponent < -3
            ):
                flash(
                    "Recipe quantities must be positive and have at most "
                    "3 decimal places.",
                    "danger"
                )
                return redirect(
                    url_for("menu.manage_recipe", product_id=product.id)
                )

            quantity = quantity.quantize(Decimal("0.001"))

            if ingredient_id in submitted_recipe:
                flash(
                    "An ingredient cannot appear more than once in a recipe.",
                    "danger"
                )
                return redirect(
                    url_for("menu.manage_recipe", product_id=product.id)
                )

            submitted_recipe[ingredient_id] = quantity

        if product.stock_tracking_enabled and not submitted_recipe:
            flash(
                "A product with stock tracking enabled must have at least one recipe ingredient.",
                "danger"
            )
            return redirect(
                url_for("menu.manage_recipe", product_id=product.id)
            )

        # -----------------------------------------
        # SAVE RECIPE ONLY
        # STOCK TRACKING IS NEVER CHANGED HERE
        # -----------------------------------------

        try:

            existing_recipes = db.session.scalars(
                select(Recipe).where(
                    Recipe.product_id == product.id
                )
            ).all()

            existing_by_ingredient = {
                recipe.ingredient_id: recipe
                for recipe in existing_recipes
            }

            selected_ingredients = {}

            if submitted_recipe:

                selected_ingredients = {
                    ingredient.id: ingredient
                    for ingredient in db.session.scalars(
                        select(Ingredient).where(
                            Ingredient.id.in_(
                                list(submitted_recipe.keys())
                            )
                        )
                    ).all()
                }

            # Every submitted ingredient must exist and be active.
            for ingredient_id in submitted_recipe:

                ingredient = selected_ingredients.get(ingredient_id)

                if ingredient is None or not ingredient.is_active:
                    raise ValueError(
                        "One or more selected ingredients are unavailable."
                    )

            # Delete recipe ingredients omitted from the submission.
            for ingredient_id, recipe in existing_by_ingredient.items():

                if ingredient_id not in submitted_recipe:
                    db.session.delete(recipe)

            # Update existing ingredients or add new ones.
            for ingredient_id, quantity in submitted_recipe.items():

                existing_recipe = existing_by_ingredient.get(ingredient_id)

                if existing_recipe:
                    existing_recipe.quantity_required = quantity

                else:
                    db.session.add(
                        Recipe(
                            product_id=product.id,
                            ingredient_id=ingredient_id,
                            quantity_required=quantity
                        )
                    )

            # Save recipe and batch yield only.
            # Do not read or modify the stock tracking checkbox.
            product.recipe_batch_yield = batch_yield

            db.session.commit()

            flash(
                "Product recipe saved successfully. "
                "Stock tracking settings were not changed.",
                "success"
            )

        except ValueError as error:

            db.session.rollback()

            flash(str(error), "danger")

        except SQLAlchemyError:

            db.session.rollback()

            current_app.logger.exception(
                "Could not save product recipe."
            )

            flash(
                "The recipe could not be saved.",
                "danger"
            )

        return redirect(
            url_for("menu.manage_recipe", product_id=product.id)
        )

    # -----------------------------------------
    # LOAD RECIPE PAGE
    # -----------------------------------------

    recipes = db.session.scalars(
        select(Recipe)
        .where(Recipe.product_id == product.id)
        .order_by(Recipe.id.asc())
    ).all()

    active_ingredients = db.session.scalars(
        select(Ingredient)
        .where(Ingredient.is_active.is_(True))
        .order_by(Ingredient.name.asc())
    ).all()

    return render_template(
        "menu/manage_recipe.html",
        product=product,
        recipes=recipes,
        active_ingredients=active_ingredients
    )


# ---------------------------------------------------------
# ENABLE / DISABLE AUTOMATIC INGREDIENT STOCK TRACKING
# ---------------------------------------------------------

@menu_bp.route(
    "/products/<int:product_id>/stock-tracking",
    methods=["POST"]
)
@login_required
def update_stock_tracking(product_id):

    if not admin_required():
        return redirect(url_for("dashboard.dashboard"))

    product = db.session.get(Product, product_id)

    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("menu.index"))

    action = request.form.get("action", "").strip().lower()

    # -----------------------------------------
    # DISABLE STOCK TRACKING
    # -----------------------------------------

    if action == "disable":

        if not product.stock_tracking_enabled:
            flash(
                "Stock tracking is already disabled.",
                "info"
            )
            return redirect(
                url_for("menu.manage_recipe", product_id=product.id)
            )

        product.stock_tracking_enabled = False

        try:
            db.session.commit()

            flash(
                "Automatic ingredient stock tracking disabled.",
                "success"
            )

        except SQLAlchemyError:

            db.session.rollback()

            current_app.logger.exception(
                "Could not disable product stock tracking."
            )

            flash(
                "Stock tracking could not be disabled.",
                "danger"
            )

        return redirect(
            url_for("menu.manage_recipe", product_id=product.id)
        )

    # -----------------------------------------
    # ENABLE STOCK TRACKING
    # -----------------------------------------

    if action != "enable":
        flash("Invalid stock tracking action.", "danger")
        return redirect(
            url_for("menu.manage_recipe", product_id=product.id)
        )

    if product.stock_tracking_enabled:
        flash(
            "Stock tracking is already enabled.",
            "info"
        )
        return redirect(
            url_for("menu.manage_recipe", product_id=product.id)
        )

    # Require explicit administrator confirmation.
    if request.form.get("recipe_verified") != "1":
        flash(
            "You must confirm that the recipe has been physically verified.",
            "danger"
        )
        return redirect(
            url_for("menu.manage_recipe", product_id=product.id)
        )

    # A product must have a valid batch yield.
    if (
        not isinstance(product.recipe_batch_yield, int)
        or product.recipe_batch_yield <= 0
    ):
        flash(
            "A valid positive batch yield is required.",
            "danger"
        )
        return redirect(
            url_for("menu.manage_recipe", product_id=product.id)
        )

    try:

        recipes = db.session.scalars(
            select(Recipe).where(
                Recipe.product_id == product.id
            )
        ).all()

        if not recipes:
            raise ValueError(
                "Add recipe ingredients before enabling stock tracking."
            )

        # Every recipe ingredient must exist, be active,
        # and have a valid positive quantity.
        for recipe in recipes:

            ingredient = db.session.get(
                Ingredient,
                recipe.ingredient_id
            )

            if ingredient is None or not ingredient.is_active:
                raise ValueError(
                    "Every recipe ingredient must exist and be active."
                )

            quantity = Decimal(str(recipe.quantity_required))

            if (
                not quantity.is_finite()
                or quantity <= 0
                or quantity > Decimal("999999999.999")
                or quantity.as_tuple().exponent < -3
            ):
                raise ValueError(
                    "The recipe contains an invalid ingredient quantity."
                )

            if not ingredient.unit or not ingredient.unit.strip():
                raise ValueError(
                    "Every recipe ingredient must have a measurement unit."
                )

        product.stock_tracking_enabled = True

        db.session.commit()

        flash(
            "Automatic ingredient stock tracking enabled. "
            "Future accepted orders will use this product's recipe.",
            "success"
        )

    except ValueError as error:

        db.session.rollback()

        flash(str(error), "danger")

    except SQLAlchemyError:

        db.session.rollback()

        current_app.logger.exception(
            "Could not enable product stock tracking."
        )

        flash(
            "Stock tracking could not be enabled.",
            "danger"
        )

    except (InvalidOperation, TypeError, ValueError):

        db.session.rollback()

        flash(
            "The recipe contains invalid ingredient data.",
            "danger"
        )

    return redirect(
        url_for("menu.manage_recipe", product_id=product.id)
    )
