from decimal import Decimal, InvalidOperation
from django import forms
from django.contrib.sitemaps import Sitemap
from django.conf import settings
from django.db import transaction
from django.db.models import Case, DecimalField, F, Q, When
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
import stripe
from .models import Order, OrderItem, Product


DEPARTMENTS = [
    ("beauty", "Beauty", "✿", [
        ("Skin Care", "✧", "jar"), ("Cleansers & Face Wash", "◒", "soap"), ("Toners", "◉", "bottle"), ("Serums", "✦", "dropper"),
        ("Moisturizers", "☁", "cream"), ("Sunscreen", "☀", "sun"), ("Face Masks", "◌", "mask"), ("K-Beauty", "✿", "kbeauty"),
        ("Makeup", "✦", "palette"), ("Face Makeup", "◉", "compact"), ("Eye Makeup", "◉", "eye"), ("Lip Makeup", "♥", "lip"),
        ("Nail Care", "✿", "nail"), ("Hair Care", "♧", "comb"), ("Shampoo & Conditioner", "◒", "shampoo"),
        ("Hair Treatments", "✦", "dropper"), ("Body Care", "♢", "lotion"), ("Bath & Shower", "◌", "bubbles"),
        ("Fragrance", "✧", "perfume"), ("Men's Grooming", "▱", "razor"), ("Beauty Tools", "⌁", "brush"),
    ]),
    ("fashion", "Fashion", "◈", [("Women", "♧", "wear"), ("Men", "♢", "wear"), ("Shoes", "◉", "shoe"), ("Bags", "▱", "bag"), ("Accessories", "✧", "jewelry")]),
    ("electronics", "Electronics", "▣", [("Audio", "♫", "audio"), ("Computers", "▰", "computer"), ("Cameras", "◉", "camera"), ("Accessories", "⌁", "tech")]),
    ("mobiles", "Mobiles", "▯", [("Smartphones", "▯", "phone"), ("Tablets", "▭", "tablet"), ("Cases & Accessories", "◫", "phone-case")]),
    ("books", "Books", "▤", [("Fiction", "▤", "book"), ("Nonfiction", "▥", "book"), ("Education", "✎", "pencil"), ("Children's Books", "☆", "book")]),
    ("home", "Home", "⌂", [("Kitchen", "⌂", "home"), ("Bedding", "▱", "home"), ("Decor", "◌", "home"), ("Storage", "▤", "home"), ("Cleaning", "✧", "home")]),
]

BEAUTY_BRANDS = [
    "CeraVe", "Cetaphil", "Garnier", "L'Oréal Paris", "La Roche-Posay", "Neutrogena", "Bioderma", "Vichy", "Eucerin", "Aveeno", "Simple", "NIVEA", "Olay", "Dove", "Vaseline", "Palmer's",
    "The Ordinary", "The Inkey List", "Minimalist", "COSRX", "Beauty of Joseon", "Anua", "Some By Mi", "Round Lab", "Laneige", "Innisfree", "Etude", "SKIN1004", "The Face Shop", "TIRTIR",
    "Maybelline", "NYX", "MAC", "Huda Beauty", "e.l.f.", "Charlotte Tilbury", "Revlon", "Colorbar", "Swiss Beauty", "Lakmé", "L.A. Girl", "Kiko Milano",
    "TRESemmé", "Pantene", "OGX", "Head & Shoulders", "Mamaearth", "Wild Stone", "Axe", "Dove Men+Care", "Old Spice", "Calvin Klein", "Davidoff", "Ajmal",
]
DEPARTMENT_BRANDS = {
    "beauty": BEAUTY_BRANDS,
    "fashion": ["Zara", "H&M", "Nike", "Adidas", "Levi's", "Puma", "Mango", "UNIQLO", "GUESS", "Calvin Klein"],
    "electronics": ["Samsung", "Sony", "ASUS", "HP", "Lenovo", "Dell", "LG", "Canon", "JBL", "AMD", "Intel"],
    "mobiles": ["Apple", "Samsung", "Xiaomi", "OnePlus", "Google Pixel", "Motorola", "OPPO", "vivo"],
    "books": ["Penguin", "HarperCollins", "Scholastic", "DK", "Oxford", "Cambridge", "Bloomsbury", "Usborne"],
    "home": ["IKEA", "Philips", "Tefal", "KitchenAid", "Bosch", "H&M Home", "Joseph Joseph", "Le Creuset"],
}

# Free-to-use editorial photos from Unsplash. These illustrate departments only;
# they are not pictures of items for sale or promises of a particular brand.
DEPARTMENT_PHOTO_CARDS = {
    "beauty": [
        ("Skin Care", "https://images.unsplash.com/photo-1729952620303-4dc47fb5d93a?auto=format&fit=crop&w=900&q=82"),
        ("Cleansers & Face Wash", "https://images.unsplash.com/photo-1745141063798-7fa04698ea80?auto=format&fit=crop&w=900&q=82"),
        ("Hair Care", "https://images.unsplash.com/photo-1739980213756-753aea153bb8?auto=format&fit=crop&w=900&q=82"),
        ("Bath & Shower", "https://images.unsplash.com/photo-1642505172984-93bf9b4d6c96?auto=format&fit=crop&w=900&q=82"),
    ],
    "fashion": [
        ("Women", "https://images.unsplash.com/photo-1788499584618-a270119f1e41?auto=format&fit=crop&w=900&q=82"),
        ("Men", "https://images.unsplash.com/photo-1786540610338-0fec664e7db4?auto=format&fit=crop&w=900&q=82"),
        ("Shoes", "https://images.unsplash.com/photo-1772909849803-e1c298df3fd9?auto=format&fit=crop&w=900&q=82"),
        ("Bags", "https://images.unsplash.com/photo-1585488433921-f2ce041b2d64?auto=format&fit=crop&w=900&q=82"),
        ("Accessories", "https://images.unsplash.com/photo-1492707892479-7bc8d5a4ee93?auto=format&fit=crop&w=900&q=82"),
    ],
    "electronics": [
        ("Computers", "https://images.unsplash.com/photo-1498049794561-7780e7231661?auto=format&fit=crop&w=900&q=82"),
        ("Audio", "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=900&q=82"),
        ("Cameras", "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=900&q=82"),
        ("Accessories", "https://images.unsplash.com/photo-1526738549149-8e07eca6c147?auto=format&fit=crop&w=900&q=82"),
    ],
    "mobiles": [
        ("Smartphones", "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=900&q=82"),
        ("Tablets", "https://images.unsplash.com/photo-1544244015-0df4b3ffc6b0?auto=format&fit=crop&w=900&q=82"),
        ("Cases & Accessories", "https://images.unsplash.com/photo-1601784551446-20c9e07cdbdb?auto=format&fit=crop&w=900&q=82"),
    ],
    "books": [
        ("Fiction", "https://images.unsplash.com/photo-1692742593503-bd08f5f54d90?auto=format&fit=crop&w=900&q=82"),
        ("Education", "https://images.unsplash.com/photo-1512820790803-83ca734da794?auto=format&fit=crop&w=900&q=82"),
        ("Children's Books", "https://images.unsplash.com/photo-1544947950-fa07a98d237f?auto=format&fit=crop&w=900&q=82"),
        ("Nonfiction", "https://images.unsplash.com/photo-1507842217343-583bb7270b66?auto=format&fit=crop&w=900&q=82"),
    ],
    "home": [
        ("Kitchen", "https://images.unsplash.com/photo-1600210492486-724fe5c67fb0?auto=format&fit=crop&w=900&q=82"),
        ("Bedding", "https://images.unsplash.com/photo-1616486338812-3dadae4b4ace?auto=format&fit=crop&w=900&q=82"),
        ("Decor", "https://images.unsplash.com/photo-1618221195710-dd6b41faaea6?auto=format&fit=crop&w=900&q=82"),
        ("Storage", "https://images.unsplash.com/photo-1538688525198-9b88f6f53126?auto=format&fit=crop&w=900&q=82"),
    ],
}

# One relevant stock photo for every category tile. The images are editorial
# inspiration from Unsplash, not listings or representations of store stock.
DEPARTMENT_CATEGORY_PHOTOS = {
    "beauty": {
        "Skin Care": "https://images.unsplash.com/photo-1729952620303-4dc47fb5d93a?auto=format&fit=crop&w=900&q=82",
        "Cleansers & Face Wash": "https://images.unsplash.com/photo-1745141063798-7fa04698ea80?auto=format&fit=crop&w=900&q=82",
        "Toners": "https://images.unsplash.com/photo-1770717984645-3e86de003cc3?auto=format&fit=crop&w=900&q=82",
        "Serums": "https://images.unsplash.com/photo-1777450793530-99a0e7b7fc53?auto=format&fit=crop&w=900&q=82",
        "Moisturizers": "https://images.unsplash.com/photo-1771053393647-a8c75798f58d?auto=format&fit=crop&w=900&q=82",
        "Sunscreen": "https://images.unsplash.com/photo-1738721796968-bc0c4a55960d?auto=format&fit=crop&w=900&q=82",
        "Face Masks": "https://images.unsplash.com/photo-1782159981559-48356f2ad4b7?auto=format&fit=crop&w=900&q=82",
        "K-Beauty": "https://images.pexels.com/photos/5468660/pexels-photo-5468660.jpeg?auto=compress&cs=tinysrgb&w=900",
        "Makeup": "https://images.unsplash.com/photo-1773387614632-61be4cb0e9d7?auto=format&fit=crop&w=900&q=82",
        "Face Makeup": "https://images.unsplash.com/photo-1759693164491-01acd5831b09?auto=format&fit=crop&w=900&q=82",
        "Eye Makeup": "https://images.unsplash.com/photo-1635877950654-990aa4f65bab?auto=format&fit=crop&w=900&q=82",
        "Lip Makeup": "https://images.unsplash.com/photo-1645961359170-c01fa306aa6b?auto=format&fit=crop&w=900&q=82",
        "Nail Care": "https://images.unsplash.com/photo-1790787064834-4431bdeb031d?auto=format&fit=crop&w=900&q=82",
        "Hair Care": "https://images.pexels.com/photos/33756885/pexels-photo-33756885.jpeg?auto=compress&cs=tinysrgb&w=900",
        "Shampoo & Conditioner": "https://images.unsplash.com/photo-1744118343793-5b4edb8ef776?auto=format&fit=crop&w=900&q=82",
        "Hair Treatments": "https://images.unsplash.com/photo-1758788390320-16e1f280cf49?auto=format&fit=crop&w=900&q=82",
        "Body Care": "https://images.unsplash.com/photo-1632841176116-68bdbd539917?auto=format&fit=crop&w=900&q=82",
        "Bath & Shower": "https://images.unsplash.com/photo-1642505172984-93bf9b4d6c96?auto=format&fit=crop&w=900&q=82",
        "Fragrance": "https://images.unsplash.com/photo-1720366788970-1f42a5e958dd?auto=format&fit=crop&w=900&q=82",
        "Men's Grooming": "https://images.unsplash.com/photo-1791090421044-1f9ea7525bed?auto=format&fit=crop&w=900&q=82",
        "Beauty Tools": "https://images.unsplash.com/photo-1526045478516-99145907023c?auto=format&fit=crop&w=900&q=82",
    },
    "fashion": {
        "Women": "https://images.unsplash.com/photo-1788499584618-a270119f1e41?auto=format&fit=crop&w=900&q=82",
        "Men": "https://images.unsplash.com/photo-1764593008673-af6056758b4a?auto=format&fit=crop&w=900&q=82",
        "Shoes": "https://images.unsplash.com/photo-1772909849803-e1c298df3fd9?auto=format&fit=crop&w=900&q=82",
        "Bags": "https://images.unsplash.com/photo-1585488433921-f2ce041b2d64?auto=format&fit=crop&w=900&q=82",
        "Accessories": "https://images.unsplash.com/photo-1492707892479-7bc8d5a4ee93?auto=format&fit=crop&w=900&q=82",
    },
    "electronics": {
        "Audio": "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=900&q=82",
        "Computers": "https://images.unsplash.com/photo-1498049794561-7780e7231661?auto=format&fit=crop&w=900&q=82",
        "Cameras": "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=900&q=82",
        "Accessories": "https://images.unsplash.com/photo-1526738549149-8e07eca6c147?auto=format&fit=crop&w=900&q=82",
    },
    "mobiles": {
        "Smartphones": "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=900&q=82",
        "Tablets": "https://images.unsplash.com/photo-1544244015-0df4b3ffc6b0?auto=format&fit=crop&w=900&q=82",
        "Cases & Accessories": "https://images.unsplash.com/photo-1601784551446-20c9e07cdbdb?auto=format&fit=crop&w=900&q=82",
    },
    "books": {
        "Fiction": "https://images.unsplash.com/photo-1692742593503-bd08f5f54d90?auto=format&fit=crop&w=900&q=82",
        "Nonfiction": "https://images.unsplash.com/photo-1507842217343-583bb7270b66?auto=format&fit=crop&w=900&q=82",
        "Education": "https://images.unsplash.com/photo-1512820790803-83ca734da794?auto=format&fit=crop&w=900&q=82",
        "Children's Books": "https://images.unsplash.com/photo-1544947950-fa07a98d237f?auto=format&fit=crop&w=900&q=82",
    },
    "home": {
        "Kitchen": "https://images.unsplash.com/photo-1556911220-bff31c812dba?auto=format&fit=crop&w=900&q=82",
        "Bedding": "https://images.unsplash.com/photo-1616486338812-3dadae4b4ace?auto=format&fit=crop&w=900&q=82",
        "Decor": "https://images.unsplash.com/photo-1618221195710-dd6b41faaea6?auto=format&fit=crop&w=900&q=82",
        "Storage": "https://images.unsplash.com/photo-1538688525198-9b88f6f53126?auto=format&fit=crop&w=900&q=82",
        "Cleaning": "https://images.unsplash.com/photo-1585421514284-efb74c2b69ba?auto=format&fit=crop&w=900&q=82",
    },
}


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


def pwa_service_worker(request):
    worker_path = settings.BASE_DIR / "static" / "service-worker.js"
    response = HttpResponse(worker_path.read_text(encoding="utf-8"), content_type="application/javascript; charset=utf-8")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response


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
    subcategory = request.GET.get("subcategory", "").strip()
    brand = request.GET.get("brand", "").strip()
    sort = request.GET.get("sort", "featured")
    min_price = request.GET.get("min_price", "").strip()
    max_price = request.GET.get("max_price", "").strip()
    in_stock = request.GET.get("in_stock") == "1"
    if query:
        products = products.filter(Q(name__icontains=query) | Q(brand__icontains=query) | Q(category__icontains=query) | Q(subcategory__icontains=query) | Q(description__icontains=query))
    if category:
        category_filter = Q(category__iexact=category)
        if category == "beauty":
            category_filter |= Q(category__iexact="korean beauty")
        elif category == "fashion":
            category_filter |= Q(category__iexact="clothing") | Q(category__iexact="shoes")
        products = products.filter(category_filter)
    if subcategory:
        products = products.filter(subcategory__iexact=subcategory)
    if brand:
        products = products.filter(brand__iexact=brand)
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
    categories = [(slug, label) for slug, label, _, _ in DEPARTMENTS]
    active_department = category if category in {slug for slug, _, _, _ in DEPARTMENTS} else "beauty"
    active_brands = DEPARTMENT_BRANDS[active_department]
    active_department_categories = next(
        subcategories for slug, _, _, subcategories in DEPARTMENTS if slug == active_department
    )
    department_photo_cards = [
        (
            photo_label,
            DEPARTMENT_CATEGORY_PHOTOS[active_department].get(photo_label, photo_url),
        )
        for photo_label, photo_url in DEPARTMENT_PHOTO_CARDS[active_department]
    ]
    active_subcategory_cards = [
        {
            "name": subcategory_name,
            "icon": subcategory_icon,
            "art_class": art_class,
            "photo_url": DEPARTMENT_CATEGORY_PHOTOS[active_department].get(
                subcategory_name, department_photo_cards[index % len(department_photo_cards)][1]
            ),
        }
        for index, (subcategory_name, subcategory_icon, art_class) in enumerate(active_department_categories)
    ]
    return render(request, "catalog/product_list.html", {
        "products": products,
        "query": query,
        "category": category,
        "subcategory": subcategory,
        "brand": brand,
        "sort": sort,
        "min_price": min_price,
        "max_price": max_price,
        "in_stock": in_stock,
        "categories": categories,
        "departments": DEPARTMENTS,
        "active_department": active_department,
        "active_brands": active_brands,
        "department_photo_cards": department_photo_cards,
        "active_subcategory_cards": active_subcategory_cards,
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
    return render(request, "catalog/cart.html", {
        "items": items, "total": total, "cart_count": count,
        "payment_ready": bool(settings.STRIPE_SECRET_KEY and settings.STRIPE_WEBHOOK_SECRET),
    })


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
        if not (settings.STRIPE_SECRET_KEY and settings.STRIPE_WEBHOOK_SECRET):
            return render(request, "catalog/checkout.html", {
                "form": form, "items": items, "total": total, "payment_ready": False,
            })
        stripe.api_key = settings.STRIPE_SECRET_KEY
        try:
            with transaction.atomic():
                product_ids = [row["product"].pk for row in items]
                locked = {
                    product.pk: product
                    for product in Product.objects.select_for_update().filter(pk__in=product_ids, is_active=True)
                }
                if len(locked) != len(product_ids) or any(
                    locked[row["product"].pk].stock_quantity < row["quantity"] for row in items
                ):
                    form.add_error(None, "A product in your cart is no longer available in that quantity. Please update your cart.")
                    return render(request, "catalog/checkout.html", {
                        "form": form, "items": items, "total": total, "payment_ready": True,
                    })
                order = Order.objects.create(**form.cleaned_data, inventory_reserved=True)
                order_items = []
                for row in items:
                    product = locked[row["product"].pk]
                    unit_price = product.current_price
                    order_items.append(OrderItem(
                        order=order, product=product, product_name=product.name,
                        unit_price=unit_price, quantity=row["quantity"],
                    ))
                    product.stock_quantity -= row["quantity"]
                    product.save(update_fields=["stock_quantity"])
                OrderItem.objects.bulk_create(order_items)
                session = stripe.checkout.Session.create(
                    mode="payment",
                    payment_method_types=["card"],
                    line_items=[{
                        "price_data": {
                            "currency": "eur",
                            "product_data": {"name": item.product_name},
                            "unit_amount": int(item.unit_price * 100),
                        },
                        "quantity": item.quantity,
                    } for item in order_items],
                    customer_email=order.email,
                    client_reference_id=str(order.reference),
                    metadata={"order_reference": str(order.reference)},
                    success_url=request.build_absolute_uri(reverse("catalog:order_confirmation", kwargs={"reference": order.reference})) + "?session_id={CHECKOUT_SESSION_ID}",
                    cancel_url=request.build_absolute_uri(reverse("catalog:order_confirmation", kwargs={"reference": order.reference})) + "?cancelled=1",
                )
                order.stripe_session_id = session.id
                order.save(update_fields=["stripe_session_id"])
            return redirect(session.url)
        except stripe.StripeError:
            if "order" in locals():
                with transaction.atomic():
                    failed_order = Order.objects.select_for_update().filter(pk=order.pk, payment_status="pending").first()
                    if failed_order and failed_order.inventory_reserved:
                        for item in failed_order.items.select_related("product"):
                            if item.product_id:
                                Product.objects.filter(pk=item.product_id).update(stock_quantity=F("stock_quantity") + item.quantity)
                        failed_order.inventory_reserved = False
                        failed_order.payment_status = "failed"
                        failed_order.status = "cancelled"
                        failed_order.save(update_fields=["inventory_reserved", "payment_status", "status"])
            return render(request, "catalog/checkout.html", {
                "form": form, "items": items, "total": total, "payment_ready": True,
                "payment_error": "We couldn't connect to secure card checkout. No charge was taken. Please try again later.",
            })
    return render(request, "catalog/checkout.html", {
        "form": form, "items": items, "total": total,
        "payment_ready": bool(settings.STRIPE_SECRET_KEY and settings.STRIPE_WEBHOOK_SECRET),
    })


@csrf_exempt
@require_POST
def stripe_webhook(request):
    if not settings.STRIPE_WEBHOOK_SECRET:
        return HttpResponse(status=503)
    try:
        event = stripe.Webhook.construct_event(
            request.body, request.headers.get("Stripe-Signature", ""), settings.STRIPE_WEBHOOK_SECRET,
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponse(status=400)

    if event.type not in ("checkout.session.completed", "checkout.session.expired"):
        return HttpResponse(status=200)
    session = event.data.object
    reference = (session.get("metadata") or {}).get("order_reference")
    if not reference:
        return HttpResponse(status=200)
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(reference=reference).first()
        if not order or order.stripe_session_id != session.get("id"):
            return HttpResponse(status=200)
        if event.type == "checkout.session.completed":
            expected_amount = int(order.total * 100)
            if session.get("payment_status") == "paid" and session.get("currency") == "eur" and session.get("amount_total") == expected_amount:
                order.payment_status = "paid"
                order.status = "confirmed"
                order.inventory_reserved = False
                order.save(update_fields=["payment_status", "status", "inventory_reserved"])
        elif order.payment_status == "pending":
            if order.inventory_reserved:
                for item in order.items.select_related("product"):
                    if item.product_id:
                        Product.objects.filter(pk=item.product_id).update(stock_quantity=F("stock_quantity") + item.quantity)
            order.inventory_reserved = False
            order.payment_status = "cancelled"
            order.status = "cancelled"
            order.save(update_fields=["inventory_reserved", "payment_status", "status"])
    return HttpResponse(status=200)


def order_confirmation(request, reference):
    order = get_object_or_404(Order.objects.prefetch_related("items"), reference=reference)
    return render(request, "catalog/order_confirmation.html", {
        "order": order, "cancelled": request.GET.get("cancelled") == "1",
    })
