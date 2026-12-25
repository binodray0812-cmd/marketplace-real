from decimal import Decimal
from django import forms
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .models import Order, OrderItem, Product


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
    return {"store_settings": StoreSettings.objects.filter(pk=1).first()}

def product_list(request):
    products = Product.objects.filter(is_active=True)
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    if query:
        products = products.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category:
        products = products.filter(category=category)
    return render(request, "catalog/product_list.html", {
        "products": products,
        "query": query,
        "category": category,
        "categories": [(value, value) for value in Product.objects.filter(is_active=True).order_by().values_list("category", flat=True).distinct()],
    })

def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk, is_active=True)
    return render(request, "catalog/product_detail.html", {"product": product})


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
