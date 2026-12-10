"""Public pages: landing, catalog, product detail."""

from django.core.paginator import Paginator
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404, render

from app.models import Category, Product, Review


def _product_qs():
    return (
        Product.objects.filter(is_active=True)
        .select_related("category", "vendor")
        .annotate(avg_rating=Avg("reviews__rating"), review_count=Count("reviews"))
        .order_by("name")
    )


def landing(request):
    featured = _product_qs()[:6]
    categories = Category.objects.annotate(n=Count("products")).order_by("-n")[:8]
    return render(request, "public/landing.html", {
        "featured": featured,
        "categories": categories,
    })


def catalog(request):
    qs = _product_qs()
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    return render(request, "public/catalog.html", {
        "page_obj": page,
        "products": page.object_list,
        "categories": Category.objects.order_by("name"),
    })


def product_detail(request, slug):
    product = get_object_or_404(_product_qs(), slug=slug)
    reviews = (
        Review.objects.filter(product=product)
        .select_related("customer")
        .order_by("-created_at")[:20]
    )
    related = (
        _product_qs()
        .filter(category=product.category)
        .exclude(pk=product.pk)[:4]
    )
    return render(request, "public/product_detail.html", {
        "product": product,
        "reviews": reviews,
        "related": related,
    })
