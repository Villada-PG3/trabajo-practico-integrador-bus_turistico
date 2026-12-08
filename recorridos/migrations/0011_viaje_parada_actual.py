from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('recorridos', '0010_compras_e_imagenes'),
    ]

    operations = [
        migrations.AddField(
            model_name='viaje',
            name='llegada_parada',
            field=models.DateTimeField(blank=True, null=True, verbose_name='Llegada a la parada actual'),
        ),
        migrations.AddField(
            model_name='viaje',
            name='parada_actual',
            field=models.PositiveSmallIntegerField(blank=True, help_text='Número de orden (desde 0) de la parada donde está el bus.', null=True, verbose_name='Parada actual'),
        ),
    ]