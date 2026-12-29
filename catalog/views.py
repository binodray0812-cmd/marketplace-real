from decimal import Decimal, InvalidOperation
from django import forms
from django.contrib.sitemaps import Sitemap
from django.db.models import Case, DecimalField, F, Q, When
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import Order, OrderItem, Product


class StoreSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return ["home", *Product.objects.filter(is_active=True).order_by("-updated_at")]

    def location(self, item):
        if item == "home":
            return reverse("catalog:product_list")
        return reverse("catalog:product_detail", kwargs={"pk": item.pk})

    def lastmod(self, item):
        return None if item == "home" else item.updated_at


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse("catalog:sitemap"))
    content = "\n".join((
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /cart/",
        "Disallow: /checkout/",
        "Disallow: /order/",
        f"Sitemap: {sitemap_url}",
        "",
    ))
    return HttpResponse(content, content_type="text/plain; charset=utf-8")


class CheckoutForm(forms.Form):
    customer_name = forms.CharField(max_length=160, label="Full name")
    email = forms.EmailField(label="Email address")
    phone = forms.CharField(max_length=40, label="Phone number")
    address = forms.CharField(max_length=240, label="Street address")
    city = forms.CharField(max_length=120)
    postal_code = forms.CharField(max_length=24, label="Postal code")
    country = forms.CharField(max_length=80, initial="Portugal")
    notes = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}), label="Delivery note (optional)")


def get_cart(request):
    cart = request.session.get("cart", {})
    items = []
    total = Decimal("0.00")
    count = 0
    for product_id, raw_quantity in cart.items():
        try:
            product = Product.objects.get(pk=int(product_id), is_active=True)
            quantity = max(1, min(int(raw_quantity), 99))
        except (Product.DoesNotExist, TypeError, ValueError):
            continue
        line_total = product.current_price * quantity
        items.append({"product": product, "quantity": quantity, "line_total": line_total})
        total += line_total
        count += quantity
    return items, total, count


def store_settings_context(request):
    from .models import StoreSettings
    cart = request.session.get("cart", {})
    cart_count = sum(max(0, min(int(quantity), 99)) for quantity in cart.values() if str(quantity).isdigit())
    raw_saved = request.session.get("wishlist", [])
    saved_ids = [int(value) for value in raw_saved if str(value).isdigit()] if isinstance(raw_saved, list) else []
    wishlist_count = Product.objects.filter(is_active=True, pk__in=saved_ids).count() if saved_ids else 0
    return {
        "store_settings": StoreSettings.objects.filter(pk=1).first(),
        "cart_count": cart_count,
        "wishlist_count": wishlist_count,
    }

def product_list(request):
    now = timezone.now()
    active_sale = Q(sale_price__lt=F("price")) & (Q(sale_starts_at__isnull=True) | Q(sale_starts_at__lte=now)) & (Q(sale_ends_at__isnull=True) | Q(sale_ends_at__gt=now))
    products = Product.objects.filter(is_active=True).annotate(
        listing_price=Case(
            When(active_sale, then=F("sale_price")),
            default=F("price"),
            output_field=DecimalField(max_digits=10, decimal_places=2),
        )
    )
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    sort = request.GET.get("sort", "featured")
    min_price = request.GET.get("min_price", "").strip()
    max_price = request.GET.get("max_price", "").strip()
    in_stock = request.GET.get("in_stock") == "1"
    if query:
        products = products.filter(Q(name__icontains=query) | Q(brand__icontains=query) | Q(category__icontains=query) | Q(description__icontains=query))
    if category:
        products = products.filter(category=category)
    if in_stock:
        products = products.filter(stock_quantity__gt=0)
    def parse_price(raw_value):
        if not raw_value:
            return None
        try:
            value = Decimal(raw_value)
        except (InvalidOperation, ValueError):
            return None
        return value if value.is_finite() and value >= 0 else None

    min_value = parse_price(min_price)
    max_value = parse_price(max_price)
    if min_price and min_value is None:
        min_price = ""
    if max_price and max_value is None:
        max_price = ""
    if min_value is not None:
        products = products.filter(listing_price__gte=min_value)
    if max_value is not None:
        products = products.filter(listing_price__lte=max_value)
    sort_options = {
        "featured": ("-is_featured", "-created_at", "name"),
        "newest": ("-created_at", "name"),
        "price_low": ("listing_price", "name"),
        "price_high": ("-listing_price", "name"),
        "name": ("name",),
    }
    if sort not in sort_options:
        sort = "featured"
    products = products.order_by(*sort_options[sort])
    categories = [(value, value) for value in Product.objects.filter(is_active=True).order_by().values_list("category", flat=True).distinct()]
    if not categories:
        categories = [
            ("beauty", "Beauty & skincare"),
            ("korean beauty", "Korean beauty"),
            ("clothing", "Clothing"),
            ("shoes", "Shoes"),
            ("home", "Home & living"),
            ("electronics", "Electronics"),
            ("accessories", "Accessories"),
        ]
    return render(request, "catalog/product_list.html", {
        "products": products,
        "query": query,
        "category": category,
        "sort": sort,
        "min_price": min_price,
        "max_price": max_price,
        "in_stock": in_stock,
        "categories": categories,
        "saved_product_ids": {
            int(value) for value in request.session.get("wishlist", [])
            if str(value).isdigit()
        } if isinstance(request.session.get("wishlist", []), list) else set(),
    })

def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    raw_saved = request.session.get("wishlist", [])
    saved_product_ids = {int(value) for value in raw_saved if str(value).isdigit()} if isinstance(raw_saved, list) else set()
    return render(request, "catalog/product_detail.html", {"product": product, "saved_product_ids": saved_product_ids})


def wishlist_view(request):
    raw_saved = request.session.get("wishlist", [])
    saved_ids = [int(value) for value in raw_saved if str(value).isdigit()] if isinstance(raw_saved, list) else []
    products = Product.objects.filter(is_active=True, pk__in=saved_ids).order_by("name")
    return render(request, "catalog/wishlist.html", {"products": products})


@require_POST
def wishlist_toggle(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    raw_saved = request.session.get("wishlist", [])
    saved_ids = [str(value) for value in raw_saved if str(value).isdigit()] if isinstance(raw_saved, list) else []
    product_id = str(product.pk)
    if product_id in saved_ids:
        saved_ids.remove(product_id)
    else:
        saved_ids.append(product_id)
    request.session["wishlist"] = saved_ids
    next_url = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = reverse("catalog:wishlist")
    return redirect(next_url)


@require_POST
def cart_add(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    if product.stock_quantity > 0:
        try:
            quantity = max(1, min(int(request.POST.get("quantity", "1")), product.stock_quantity, 99))
        except ValueError:
            quantity = 1
        cart = request.session.get("cart", {})
        cart[str(product.pk)] = min(int(cart.get(str(product.pk), 0)) + quantity, product.stock_quantity, 99)
        request.session["cart"] = cart
    return redirect("catalog:cart")


def cart_view(request):
    items, total, count = get_cart(request)
    return render(request, "catalog/cart.html", {"items": items, "total": total, "cart_count": count})


@require_POST
def cart_update(request, pk):
    cart = request.session.get("cart", {})
    product = get_object_or_404(Product, pk=pk)
    try:
        quantity = int(request.POST.get("quantity", "1"))
    except ValueError:
        quantity = 1
    if quantity <= 0:
        cart.pop(str(pk), None)
    elif product.is_active and product.stock_quantity:
        cart[str(pk)] = min(quantity, product.stock_quantity, 99)
    else:
        cart.pop(str(pk), None)
    request.session["cart"] = cart
    return redirect("catalog:cart")


def checkout(request):
    items, total, count = get_cart(request)
    if not items:
        return redirect("catalog:cart")
    form = CheckoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        order = Order.objects.create(**form.cleaned_data)
        OrderItem.objects.bulk_create([
            OrderItem(order=order, product=row["product"], product_name=row["product"].name,
                      unit_price=row["product"].current_price, quantity=row["quantity"])
            for row in items
        ])
        request.session["cart"] = {}
        request.session.modified = True
        return redirect("catalog:order_confirmation", reference=order.reference)
    return render(request, "catalog/checkout.html", {"form": form, "items": items, "total": total})


def order_confirmation(request, reference):
    order = get_object_or_404(Order.objects.prefetch_related("items"), reference=reference)
    return render(request, "catalog/order_confirmation.html", {"order": order})
