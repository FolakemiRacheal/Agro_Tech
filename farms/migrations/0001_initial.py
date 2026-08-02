import django.contrib.gis.db.models.fields
from django.db import migrations, models
import uuid

class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='Farm',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('crop_name', models.CharField(max_length=100)),
                ('harvest_quantity', models.DecimalField(decimal_places=2, max_digits=10)),
                ('harvest_date', models.DateField()),
                ('status', models.CharField(choices=[('posted', 'Posted'), ('matched', 'Driver Matched'), ('in_transit', 'In Transit'), ('delivered', 'Delivered'), ('cancelled', 'Cancelled')], default='posted', max_length=20)),
                ('pickup_time', models.DateTimeField(blank=True, null=True)),
                ('destination', models.CharField(blank=True, max_length=200)),
                ('notes', models.TextField(blank=True)),
                ('location', django.contrib.gis.db.models.fields.PointField(srid=4326)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Farm Harvest',
                'verbose_name_plural': 'Farm Harvests',
                'ordering': ['-created_at'],
            },
        ),
    ]
