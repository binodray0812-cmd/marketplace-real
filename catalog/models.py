import uuid
from django.db import models
from django.utils import timezone

class Product(models.Model):
    CATEGORY_CHOICES = [
        ("beauty", "Beauty"),
        ("clothing", "Clothing"),
        ("shoes", "Shoes"),
        ("home", "Home"),
        ("other", "Other"),
    ]
    name = models.CharField(max_length=160)
    category = models.CharField(max_length=80, default="Other")
    subcategory = models.CharField(max_length=80, blank=True, help_text="Example: Skin Care, Hair Care, Makeup, or K-Beauty.")
    brand = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    sale_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    sale_starts_at = models.DateTimeField(null=True, blank=True, help_text="Optional; use Portugal local time.")
    sale_ends_at = models.DateTimeField(null=True, blank=True, help_text="Optional; use Portugal local time.")
    is_featured = models.BooleanField(default=False)
    stock_quantity = models.PositiveIntegerField(default=0)
    photo = models.ImageField(upload_to="products/", blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def current_price(self):
        now = timezone.now()
        if self.sale_price is None or self.sale_price >= self.price:
            return self.price
        if self.sale_starts_at and now < self.sale_starts_at:
            return self.price
        if self.sale_ends_at and now >= self.sale_ends_at:
            return self.price
        return self.sale_price


class Order(models.Model):
    STATUS_CHOICES = [
        ("new", "New — payment and fulfilment required"),
        ("confirmed", "Confirmed"),
        ("shipped", "Shipped"),
        ("complete", "Complete"),
        ("cancelled", "Cancelled"),
    ]
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    customer_name = models.CharField(max_length=160)
    email = models.EmailField()
    phone = models.CharField(max_length=40)
    address = models.CharField(max_length=240)
    city = models.CharField(max_length=120)
    postal_code = models.CharField(max_length=24)
    country = models.CharField(max_length=80, default="Portugal")
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="new")
    PAYMENT_STATUS_CHOICES = [
        ("pending", "Payment pending"),
        ("paid", "Paid"),
        ("failed", "Payment failed"),
        ("cancelled", "Checkout expired"),
    ]
    payment_status = models.CharField(max_length=16, choices=PAYMENT_STATUS_CHOICES, default="pending")
    stripe_session_id = models.CharField(max_length=255, blank=True, db_index=True)
    inventory_reserved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order {str(self.reference)[:8]} — {self.customer_name}"

    @property
    def total(self):
        return sum((item.line_total for item in self.items.all()), start=0)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=160)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f"{self.quantity} × {self.product_name}"


class StoreSettings(models.Model):
    site_name = models.CharField(max_length=80, default="YourMarket")
    tagline = models.CharField(max_length=180, default="Find things you love")
    announcement = models.CharField(max_length=220, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    shipping_message = models.CharField(max_length=180, default="Delivery details are confirmed at checkout.")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "store settings"
        verbose_name_plural = "store settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return "Store settings"
