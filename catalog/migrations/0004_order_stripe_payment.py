from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0003_storesettings_product_brand_product_is_featured_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="payment_status",
            field=models.CharField(
                choices=[
                    ("pending", "Payment pending"),
                    ("paid", "Paid"),
                    ("failed", "Payment failed"),
                    ("cancelled", "Checkout expired"),
                ],
                default="pending",
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="stripe_session_id",
            field=models.CharField(blank=True, db_index=True, max_length=255),
        ),
        migrations.AddField(
            model_name="order",
            name="inventory_reserved",
            field=models.BooleanField(default=False),
        ),
    ]
