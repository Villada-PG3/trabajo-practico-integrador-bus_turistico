from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("recorridos", "0012_compra_usuario"),
    ]

    operations = [
        migrations.AddField(
            model_name="compra",
            name="asientos",
            field=models.JSONField(blank=True, default=list, verbose_name="Asientos"),
        ),
    ]
