
import os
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
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import Category, Product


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

    except (ValueError, InvalidOperation):
        return None

    if (
        not price.is_finite()
        or price <= Decimal("0")
        or price > Decimal("99999999.99")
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

    # Search by product name or description.
    if search_query:

        search_pattern = f"%{search_query}%"

        product_query = product_query.where(
            or_(
                Product.name.ilike(search_pattern),
                Product.description.ilike(search_pattern)
            )
        )

    # Filter by category.
    if selected_category.isdigit():

        product_query = product_query.where(
            Product.category_id == int(selected_category)
        )

    # Filter by availability.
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

        flash(
            "Category name is required.",
            "danger"
        )

        return redirect(url_for("menu.index"))

    existing = db.session.scalar(
        select(Category).where(
            func.lower(Category.name) == name.lower()
        )
    )

    if existing:

        flash(
            "This category already exists.",
            "warning"
        )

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

    flash(
        "Category added successfully.",
        "success"
    )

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

        flash(
            "Category not found.",
            "danger"
        )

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

    flash(
        "Category status updated.",
        "success"
    )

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

        flash(
            "Please select a valid category.",
            "danger"
        )

        return redirect(url_for("menu.index"))

    price = validate_product_price(price_input)

    if price is None:

        flash(
            "Enter a valid price greater than zero.",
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

    flash(
        "Product added successfully.",
        "success"
    )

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

        flash(
            "Product not found.",
            "danger"
        )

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

        flash(
            "Product not found.",
            "danger"
        )

        return redirect(url_for("menu.index"))

    categories = db.session.scalars(
        select(Category).order_by(Category.name)
    ).all()

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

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
                "Enter a valid price greater than zero.",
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

        # Delete the old image only after successful database update.
        if new_image_filename and old_image_filename:

            try:
                delete_product_image(old_image_filename)

            except OSError:

                current_app.logger.exception(
                    "Could not delete the previous product image."
                )

        flash(
            "Product updated successfully.",
            "success"
        )

        return redirect(url_for("menu.index"))

    return render_template(
        "menu/edit_product.html",
        product=product,
        categories=categories
    )


# ---------------------------------------------------------
# ENABLE / DISABLE PRODUCT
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

        flash(
            "Product not found.",
            "danger"
        )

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

    flash(
        "Product availability updated.",
        "success"
    )

    return redirect(url_for("menu.index"))
