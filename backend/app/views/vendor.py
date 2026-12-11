"""Vendor HTML views: dashboard, products, stock, orders."""

from django.contrib import messages
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_http_methods

from app.decorators import require_role_html
from app.forms import ProductForm, StockAdjustForm
from app.models import Category, Product, StockMovement, VendorOrder, VendorProfile
from app.services import reporting
from app.services.stock import adjust_stock


def _vendor(user):
    return get_object_or_404(VendorProfile, user=user)


def _unique_slug(name: str, exclude_pk=None) -> str:
    base = slugify(name)[:200] or "product"
    slug = base
    i = 2
    qs = Product.objects.all()
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=slug).exists():
        slug = f"{base}-{i}"
        i += 1
    return slug


@require_role_html("vendor")
def dashboard(request):
    vendor = _vendor(request.user)
    products = Product.objects.filter(vendor=vendor, is_active=True)
    return render(request, "vendor/dashboard.html", {
        "vendor": vendor,
        "active_product_count": products.count(),
        "low_stock_count": products.filter(stock_quantity__lte=F("low_stock_threshold")).count(),
        "open_order_count": VendorOrder.objects.filter(
            vendor=vendor,
            status__in=[VendorOrder.Status.PENDING, VendorOrder.Status.CONFIRMED, VendorOrder.Status.PACKED],
        ).count(),
        "low_stock_products": reporting.low_stock_products(vendor, limit=5),
    })


@require_role_html("vendor")
def product_list(request):
    vendor = _vendor(request.user)
    products = (
        Product.objects.filter(vendor=vendor)
        .select_related("category")
        .order_by("-created_at")
    )
    return render(request, "vendor/product_list.html", {
        "vendor": vendor,
        "products": products,
    })


@require_role_html("vendor")
@require_http_methods(["GET", "POST"])
def product_create(request):
    vendor = _vendor(request.user)
    if request.method == "POST":
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save(commit=False)
            product.vendor = vendor
            product.slug = _unique_slug(product.name)
            product.save()
            messages.success(request, f"Product '{product.name}' created.")
            return redirect("vendor_products")
    else:
        form = ProductForm()
    return render(request, "vendor/product_form.html", {
        "form": form,
        "title": "New product",
        "categories": Category.objects.order_by("name"),
    })


@require_role_html("vendor")
@require_http_methods(["GET", "POST"])
def product_edit(request, pk):
    vendor = _vendor(request.user)
    product = get_object_or_404(Product, pk=pk, vendor=vendor)
    old_name = product.name
    if request.method == "POST":
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            product = form.save(commit=False)
            if product.name != old_name:
                product.slug = _unique_slug(product.name, exclude_pk=pk)
            product.save()
            messages.success(request, "Product updated.")
            return redirect("vendor_products")
    else:
        form = ProductForm(instance=product)
    return render(request, "vendor/product_form.html", {
        "form": form,
        "title": f"Edit {product.name}",
        "product": product,
        "categories": Category.objects.order_by("name"),
    })


@require_role_html("vendor")
@require_http_methods(["GET", "POST"])
def stock_adjust(request, pk):
    vendor = _vendor(request.user)
    product = get_object_or_404(Product, pk=pk, vendor=vendor)
    if request.method == "POST":
        form = StockAdjustForm(request.POST)
        if form.is_valid():
            try:
                adjust_stock(
                    product.pk,
                    form.cleaned_data["delta"],
                    StockMovement.Reason.ADJUSTMENT,
                    request.user,
                    form.cleaned_data.get("note", ""),
                )
            except ValueError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(request, "Stock adjusted.")
                return redirect("vendor_stock_adjust", pk=pk)
    else:
        form = StockAdjustForm()
    movements = product.stock_movements.select_related("created_by")[:25]
    return render(request, "vendor/stock.html", {
        "product": product,
        "form": form,
        "movements": movements,
    })


@require_role_html("vendor")
def order_list(request):
    vendor = _vendor(request.user)
    vendor_orders = (
        VendorOrder.objects.filter(vendor=vendor)
        .select_related("order__customer")
        .order_by("-created_at")
    )
    return render(request, "vendor/order_list.html", {
        "vendor": vendor,
        "vendor_orders": vendor_orders,
    })


@require_role_html("vendor")
def order_detail(request, pk):
    vendor = _vendor(request.user)
    vendor_order = get_object_or_404(
        VendorOrder.objects.select_related("order__customer")
        .prefetch_related("items__product"),
        pk=pk,
        vendor=vendor,
    )
    return render(request, "vendor/order_detail.html", {
        "vendor": vendor,
        "vendor_order": vendor_order,
    })
