import django.core.validators
import django.utils.timezone
from django.db import migrations, models
import django.db.models.deletion
from decimal import Decimal
import datetime


class Migration(migrations.Migration):

    dependencies = [
        ("farms", "0003_weatherreport"),
        ("ums", "0002_add_laborer_and_cooperative_roles"),
    ]

    operations = [
        migrations.CreateModel(
            name="Alert",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=160)),
                ("message", models.TextField()),
                ("severity", models.CharField(choices=[("info", "Information"), ("warning", "Warning"), ("high", "High risk"), ("success", "Success")], default="info", max_length=10)),
                ("is_read", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("recipient", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="alerts", to="ums.profile")),
                ("related_farm", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="alerts", to="farms.farm")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddField(
            model_name="farm",
            name="quantity_unit",
            field=models.CharField(default="tonnes", max_length=30),
        ),
        migrations.AddField(
            model_name="farm",
            name="location_name",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.CreateModel(
            name="Cooperative",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("members", models.ManyToManyField(blank=True, related_name="cooperatives", to="ums.profile")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="owned_cooperatives", to="ums.profile")),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="LaborRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("workers_needed", models.PositiveSmallIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ("daily_pay", models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(Decimal("0.01"))])),
                ("start_date", models.DateField()),
                ("start_time", models.TimeField(default=datetime.time(8, 0))),
                ("duration_days", models.PositiveSmallIntegerField(default=1, validators=[django.core.validators.MinValueValidator(1)])),
                ("skills", models.CharField(blank=True, max_length=250)),
                ("status", models.CharField(choices=[("open", "Open"), ("filled", "Filled"), ("cancelled", "Cancelled")], default="open", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("accepted_workers", models.ManyToManyField(blank=True, related_name="accepted_labor_requests", to="ums.profile")),
                ("farm", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="labor_requests", to="farms.farm")),
                ("farmer", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="labor_requests", to="ums.profile")),
            ],
            options={"ordering": ["start_date", "-created_at"]},
        ),
        migrations.CreateModel(
            name="Order",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("quantity", models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(Decimal("0.01"))])),
                ("unit_price", models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True, validators=[django.core.validators.MinValueValidator(Decimal("0"))])),
                ("delivery_point", models.CharField(max_length=200)),
                ("status", models.CharField(choices=[("placed", "Placed"), ("confirmed", "Confirmed"), ("fulfilled", "Fulfilled"), ("cancelled", "Cancelled")], default="placed", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("buyer", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="orders", to="ums.profile")),
                ("farm", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="orders", to="farms.farm")),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
