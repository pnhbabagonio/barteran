"""Lightweight object factories for tests."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils.text import slugify

from app.models import (
    Cart, CartItem, Category, Product, UserProfile, UserRole, VendorProfile,
)

User = get_user_model()


def make_user(username="u", role=UserRole.CUSTOMER, password="test-pass-123"):
    user = User.objects.create_user(username=username, password=password)
    profile, _ = UserProfile.objects.get_or_create(user=user)
    profile.role = role
    profile.save()
    return user


def make_vendor(username="vendor", company="Test Vendor"):
    user = make_user(username=username, role=UserRole.VENDOR)
    return VendorProfile.objects.create(
        user=user,
        company_name=company,
        slug=slugify(company),
    )


def make_category(name="Test Category"):
    category, _ = Category.objects.get_or_create(name=name, defaults={"slug": slugify(name)})
    return category


def make_product(vendor, category=None, name="Widget", price="10.00", stock=10):
    category = category or make_category()
    return Product.objects.create(
        vendor=vendor,
        category=category,
        name=name,
        slug=f"{slugify(name)}-{vendor.slug}",
        price=Decimal(price),
        stock_quantity=stock,
    )


def make_cart(user, *items):
    cart = Cart.objects.create(user=user)
    for product, qty in items:
        CartItem.objects.create(cart=cart, product=product, quantity=qty)
    return cart

