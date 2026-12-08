import django.core.validators
import django.db.models.deletion
import recorridos.models
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('recorridos', '0009_modelo_base_auditoria'),
    ]

    operations = [
        migrations.CreateModel(
            name='Compra',
            fields=[
                ('creado_en', models.DateTimeField(auto_now_add=True, verbose_name='Fecha de creación')),
                ('actualizado_en', models.DateTimeField(auto_now=True, verbose_name='Fecha de modificación')),
                ('id_compra', models.AutoField(primary_key=True, serialize=False)),
                ('codigo', models.CharField(default=recorridos.models._generar_codigo_boleto, editable=False, help_text='Código del boleto con el que el cliente consulta su compra.', max_length=12, unique=True)),
                ('nombre_cliente', models.CharField(max_length=150)),
                ('email', models.EmailField(max_length=254)),
                ('cantidad_pasajeros', models.PositiveSmallIntegerField(default=1, validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(10)])),
                ('viaje', models.ForeignKey(db_column='id_viaje', on_delete=django.db.models.deletion.PROTECT, related_name='compras', to='recorridos.viaje')),
            ],
            options={
                'verbose_name': 'Compra',
                'verbose_name_plural': 'Compras',
                'ordering': ['-creado_en'],
            },
        ),
        migrations.CreateModel(
            name='ImagenAtractivo',
            fields=[
                ('creado_en', models.DateTimeField(auto_now_add=True, verbose_name='Fecha de creación')),
                ('actualizado_en', models.DateTimeField(auto_now=True, verbose_name='Fecha de modificación')),
                ('id_imagen_atractivo', models.AutoField(primary_key=True, serialize=False)),
                ('imagen', models.ImageField(upload_to='atractivos/galeria/')),
                ('atractivo', models.ForeignKey(db_column='id_atractivo', on_delete=django.db.models.deletion.CASCADE, related_name='imagenes', to='recorridos.atractivo')),
            ],
            options={
                'verbose_name': 'Imagen de atractivo',
                'verbose_name_plural': 'Imágenes de atractivos',
                'ordering': ['creado_en'],
            },
        ),
        migrations.CreateModel(
            name='ImagenParada',
            fields=[
                ('creado_en', models.DateTimeField(auto_now_add=True, verbose_name='Fecha de creación')),
                ('actualizado_en', models.DateTimeField(auto_now=True, verbose_name='Fecha de modificación')),
                ('id_imagen_parada', models.AutoField(primary_key=True, serialize=False)),
                ('imagen', models.ImageField(upload_to='paradas/galeria/')),
                ('parada', models.ForeignKey(db_column='id_parada', on_delete=django.db.models.deletion.CASCADE, related_name='imagenes', to='recorridos.parada')),
            ],
            options={
                'verbose_name': 'Imagen de parada',
                'verbose_name_plural': 'Imágenes de paradas',
                'ordering': ['creado_en'],
            },
        ),
    ]