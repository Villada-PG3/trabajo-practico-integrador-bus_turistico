from django.db import migrations, models
from django.utils import timezone


def completar_fechas_existentes(apps, schema_editor):
    # Los registros previos no tenían auditoría; se inicializan con la fecha
    # de esta migración antes de convertir las columnas en obligatorias.
    modelos = (
        "Atractivo",
        "Autobus",
        "Chofer",
        "Parada",
        "Recorrido",
        "Reparacion",
        "Viaje",
    )
    ahora = timezone.now()
    for nombre_modelo in modelos:
        modelo = apps.get_model("recorridos", nombre_modelo)
        modelo.objects.using(schema_editor.connection.alias).filter(
            creado_en__isnull=True,
        ).update(creado_en=ahora, actualizado_en=ahora)


class Migration(migrations.Migration):

    dependencies = [
        ("recorridos", "0008_alter_chofer_options"),
    ]

    operations = [
        migrations.AddField(
            model_name="atractivo",
            name="actualizado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AddField(
            model_name="atractivo",
            name="creado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AddField(
            model_name="autobus",
            name="actualizado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AddField(
            model_name="autobus",
            name="creado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AddField(
            model_name="chofer",
            name="actualizado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AddField(
            model_name="chofer",
            name="creado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AddField(
            model_name="parada",
            name="actualizado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AddField(
            model_name="parada",
            name="creado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AddField(
            model_name="recorrido",
            name="actualizado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AddField(
            model_name="recorrido",
            name="creado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AddField(
            model_name="reparacion",
            name="actualizado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AddField(
            model_name="reparacion",
            name="creado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AddField(
            model_name="viaje",
            name="actualizado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AddField(
            model_name="viaje",
            name="creado_en",
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.RunPython(
            completar_fechas_existentes,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="atractivo",
            name="actualizado_en",
            field=models.DateTimeField(
                auto_now=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AlterField(
            model_name="atractivo",
            name="creado_en",
            field=models.DateTimeField(
                auto_now_add=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AlterField(
            model_name="autobus",
            name="actualizado_en",
            field=models.DateTimeField(
                auto_now=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AlterField(
            model_name="autobus",
            name="creado_en",
            field=models.DateTimeField(
                auto_now_add=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AlterField(
            model_name="chofer",
            name="actualizado_en",
            field=models.DateTimeField(
                auto_now=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AlterField(
            model_name="chofer",
            name="creado_en",
            field=models.DateTimeField(
                auto_now_add=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AlterField(
            model_name="parada",
            name="actualizado_en",
            field=models.DateTimeField(
                auto_now=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AlterField(
            model_name="parada",
            name="creado_en",
            field=models.DateTimeField(
                auto_now_add=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AlterField(
            model_name="recorrido",
            name="actualizado_en",
            field=models.DateTimeField(
                auto_now=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AlterField(
            model_name="recorrido",
            name="creado_en",
            field=models.DateTimeField(
                auto_now_add=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AlterField(
            model_name="reparacion",
            name="actualizado_en",
            field=models.DateTimeField(
                auto_now=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AlterField(
            model_name="reparacion",
            name="creado_en",
            field=models.DateTimeField(
                auto_now_add=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AlterField(
            model_name="viaje",
            name="actualizado_en",
            field=models.DateTimeField(
                auto_now=True,
                verbose_name="Fecha de modificación",
            ),
        ),
        migrations.AlterField(
            model_name="viaje",
            name="creado_en",
            field=models.DateTimeField(
                auto_now_add=True,
                verbose_name="Fecha de creación",
            ),
        ),
        migrations.AlterField(
            model_name="chofer",
            name="activo",
            field=models.BooleanField(
                default=True,
                verbose_name="Estado activo",
            ),
        ),
    ]
