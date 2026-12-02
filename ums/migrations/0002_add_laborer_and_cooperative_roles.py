from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ums", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("farmer", "Farmer"),
                    ("transporter", "Transporter"),
                    ("buyer", "Buyer"),
                    ("laborer", "Laborer"),
                    ("cooperative", "Cooperative"),
                    ("admin", "Admin"),
                ],
                max_length=15,
            ),
        ),
        migrations.AlterField(
            model_name="profile",
            name="role",
            field=models.CharField(
                choices=[
                    ("farmer", "Farmer"),
                    ("transporter", "Transporter"),
                    ("buyer", "Buyer"),
                    ("laborer", "Laborer"),
                    ("cooperative", "Cooperative"),
                ],
                max_length=20,
            ),
        ),
    ]
