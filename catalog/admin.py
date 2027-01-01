from django.contrib import admin
from .models import Order, OrderItem, Product, StoreSettings

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "brand", "category", "price", "sale_price", "stock_quantity", "is_active", "is_featured", "updated_at")
    list_filter = ("category", "is_active")
    search_fields = ("name", "brand", "description")
    list_editable = ("price", "sale_price", "stock_quantity", "is_active", "is_featured")
    fieldsets = (
        ("Product details", {"fields": ("name", "brand", "category", "subcategory", "description", "photo")} ),
        ("Price and promotion", {"fields": ("price", "sale_price", "sale_starts_at", "sale_ends_at")} ),
        ("Availability", {"fields": ("stock_quantity", "is_active", "is_featured")} ),
    )


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product", "product_name", "unit_price", "quantity")
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("short_reference", "customer_name", "email", "payment_status", "status", "created_at")
    list_filter = ("payment_status", "status", "created_at", "country")
    search_fields = ("customer_name", "email", "phone", "reference")
    readonly_fields = ("reference", "created_at", "payment_status", "stripe_session_id")
    list_editable = ("status",)
    inlines = (OrderItemInline,)

    @admin.display(description="Order")
    def short_reference(self, obj):
        return str(obj.reference)[:8]


@admin.register(StoreSettings)
class StoreSettingsAdmin(admin.ModelAdmin):
    fields = ("site_name", "tagline", "announcement", "contact_email", "contact_phone", "shipping_message", "updated_at")
    readonly_fields = ("updated_at",)

    def has_add_permission(self, request):
        return not StoreSettings.objects.exists()
