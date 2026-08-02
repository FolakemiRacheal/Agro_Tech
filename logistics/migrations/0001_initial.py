import django.contrib.gis.db.models.fields
from django.db import migrations, models
import uuid

class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='Trip',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('status', models.CharField(choices=[('PENDING', 'Pending'), ('EN_ROUTE', 'En Route to Farm'), ('LOADING', 'Loading'), ('IN_TRANSIT', 'In Transit to Market'), ('COMPLETED', 'Delivered'), ('WEATHER_DELAY', 'Delayed by Weather'), ('CANCELLED', 'Cancelled')], default='PENDING', max_length=20)),
                ('weather_risk_score', models.IntegerField(default=0)),
                ('scheduled_at', models.DateTimeField()),
                ('started_at', models.DateTimeField(blank=True, null=True)),
                ('delivered_at', models.DateTimeField(blank=True, null=True)),
                ('estimated_distance_km', models.DecimalField(blank=True, decimal_places=2, max_digits=7, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Trip',
                'verbose_name_plural': 'Trips',
                'ordering': ['-scheduled_at'],
            },
        ),
        migrations.CreateModel(
            name='Vehicle',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('truck_type', models.CharField(max_length=50)),
                ('max_capacity', models.DecimalField(decimal_places=2, max_digits=5)),
                ('plate_number', models.CharField(blank=True, max_length=20)),
                ('current_location', django.contrib.gis.db.models.fields.PointField(srid=4326)),
                ('is_available', models.BooleanField(default=True)),
                ('last_updated', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Vehicle',
                'verbose_name_plural': 'Vehicles',
            },
        ),
    ]
