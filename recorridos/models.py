import random
import secrets

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone
from django.conf import settings

# Antes, esta base mezclaba fechas de auditoría con el estado "activo", pero
# ningún modelo la heredaba. Ahora las fechas son comunes y el estado activo
# queda reservado para las entidades que realmente lo usan.
class ModeloBase(models.Model):
    creado_en = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de creación")
    actualizado_en = models.DateTimeField(auto_now=True, verbose_name="Fecha de modificación")

    class Meta:
        abstract = True


class ModeloActivable(ModeloBase):
    activo = models.BooleanField(default=True, verbose_name="Estado activo")

    class Meta:
        abstract = True

    def desactivar(self):
        self.activo = False
        self.save(update_fields=["activo", "actualizado_en"])


# Antes las entidades principales heredaban directamente de Model y no
# compartían auditoría; ahora heredan ModeloBase. Las tablas de asociación no.
class Chofer(ModeloActivable):
    legajo = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    dni = models.CharField(max_length=20, unique=True, null=True, blank=True, verbose_name="DNI / Cédula")
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="chofer",
        verbose_name="Usuario del sistema",
        help_text="Cuenta con la que este chofer inicia sesión en el panel.",
    )

    @property
    def nombre_completo(self):
        return f"{self.nombre} {self.apellido}"

    def __str__(self):
        return f"{self.apellido}, {self.nombre}"

    class Meta:
        verbose_name = "Chofer"
        verbose_name_plural = "Choferes"
        ordering = ["apellido", "nombre"]


class Autobus(ModeloBase):
    ESTADOS = [
        ("OPERATIVO", "Operativo"),
        ("EN_REPARACION", "En Reparación"),
        ("FUERA_DE_SERVICIO", "Fuera de Servicio"),
    ]

    id_bus = models.AutoField(primary_key=True)
    patente = models.CharField(max_length=10)
    numero_unidad = models.IntegerField()
    fecha_compra = models.DateField()
    estado = models.CharField(max_length=50, choices=ESTADOS, default="OPERATIVO")

    @property
    def en_reparacion(self):
        """True si el bus tiene alguna reparación sin fecha de fin."""
        return self.estado == "EN_REPARACION" or (
            bool(self.pk) and self.reparaciones.filter(fecha_fin__isnull=True).exists()
        )

    def __str__(self):
        return f"Unidad {self.numero_unidad} ({self.patente})"

    class Meta:
        verbose_name = "Autobús"
        verbose_name_plural = "Autobuses"
        ordering = ["numero_unidad"]


class Recorrido(ModeloBase):
    FRECUENCIAS = [
        (20, "Cada 20 minutos"),
        (30, "Cada 30 minutos"),
    ]

    id_recorrido = models.AutoField(primary_key=True)
    color = models.CharField(
        max_length=30, unique=True,
        help_text="Nombre del color que identifica al recorrido (ej. Verde)",
    )
    color_hex = models.CharField(
        max_length=7, default="#2563eb",
        validators=[RegexValidator(r"^#[0-9a-fA-F]{6}$", "Usá el formato #RRGGBB (ej. #16a34a).")],
        help_text="Color en formato hexadecimal, ej. #16a34a",
    )
    descripcion = models.TextField(blank=True)
    frecuencia_minutos = models.PositiveSmallIntegerField(
        choices=FRECUENCIAS, default=30, help_text="Cada cuántos minutos pasa un bus",
    )
    hora_inicio = models.TimeField(help_text="Salida del primer bus desde la primera parada")
    hora_fin = models.TimeField(help_text="Llegada aproximada del último bus a la última parada")
    duracion_aproximada = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Duración del circuito completo, en minutos")
    paradas = models.ManyToManyField(
        "Parada", through="RecorridoParada", related_name="recorridos")

    @property
    def nombre(self):
        return f"Recorrido {self.color}"

    @property
    def asientos_reservados(self):
        generador = random.Random(self.pk)
        return tuple(sorted(generador.sample(ASIENTOS_DISPONIBLES, 4)))

    def cantidad_paradas(self):
        return self.paradas_asociadas.count()

    def clean(self):
        if self.hora_inicio and self.hora_fin and self.hora_fin <= self.hora_inicio:
            raise ValidationError({"hora_fin": "La hora de finalización debe ser posterior a la de inicio."})

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name = "Recorrido"
        verbose_name_plural = "Recorridos"
        ordering = ["color"]


class Atractivo(ModeloBase):
    id_atractivo = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    imagen = models.ImageField(upload_to="atractivos/", blank=True, null=True)
    calificacion = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Calificación en estrellas (1 a 5)",
    )

    @property
    def calificacion_estrellas(self):
        return f"{self.calificacion:.1f}"

    @property
    def estrellas(self):
        """Representación visual, ej. ★★★★☆"""
        return "★" * self.calificacion + "☆" * (5 - self.calificacion)

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name = "Atractivo"
        verbose_name_plural = "Atractivos"
        ordering = ["nombre"]


class Parada(ModeloBase):
    id_parada = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=150)
    direccion = models.CharField(max_length=200)
    descripcion = models.TextField(blank=True)
    imagen = models.ImageField(upload_to="paradas/", blank=True, null=True)
    atractivos = models.ManyToManyField(
        Atractivo, through="ParadaAtractivo", related_name="paradas", blank=True,
    )

    def cantidad_atractivos(self):
        return self.atractivos.count()

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name = "Parada"
        verbose_name_plural = "Paradas"
        ordering = ["nombre"]


class RecorridoParada(models.Model):
    id_recorrido_parada = models.AutoField(primary_key=True)
    recorrido = models.ForeignKey(
        Recorrido, on_delete=models.CASCADE, db_column="id_recorrido", related_name="paradas_asociadas",
    )
    parada = models.ForeignKey(
        Parada, on_delete=models.CASCADE, db_column="id_parada", related_name="recorridos_asociados",
    )
    orden = models.PositiveSmallIntegerField()

    def __str__(self):
        return f"{self.recorrido} - {self.parada} (Orden {self.orden})"

    class Meta:
        verbose_name = "Recorrido-Parada"
        verbose_name_plural = "Recorrido-Paradas"
        ordering = ["recorrido", "orden"]
        constraints = [
            models.UniqueConstraint(fields=["recorrido", "orden"], name="uniq_orden_por_recorrido"),
            models.UniqueConstraint(fields=["recorrido", "parada"], name="uniq_parada_por_recorrido"),
        ]


class ParadaAtractivo(models.Model):
    id_parada_atractivo = models.AutoField(primary_key=True)
    parada = models.ForeignKey(Parada, on_delete=models.CASCADE, db_column="id_parada")
    atractivo = models.ForeignKey(Atractivo, on_delete=models.CASCADE, db_column="id_atractivo")
    distancia_metros = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Distancia aproximada desde la parada hasta el atractivo, en metros",
        null=True, blank=True
    )

    def __str__(self):
        return f"{self.parada} - {self.atractivo}"

    class Meta:
        verbose_name = "Parada-Atractivo"
        verbose_name_plural = "Parada-Atractivos"
        constraints = [
            models.UniqueConstraint(fields=["parada", "atractivo"], name="uniq_atractivo_por_parada"),
        ]


class Viaje(ModeloBase):
    ESTADOS_VIAJE = [
        ("PROGRAMADO", "Programado"),
        ("EN_CURSO", "En curso"),
        ("FINALIZADO", "Finalizado"),
        ("CANCELADO", "Cancelado"),
    ]

    id_viaje = models.AutoField(primary_key=True)

    estado = models.CharField(
        max_length=20,
        choices=ESTADOS_VIAJE,
        default="PROGRAMADO"
    )
    fecha_hora_inicio_programada = models.DateTimeField()
    fecha_hora_inicio_real = models.DateTimeField(blank=True, null=True)
    fecha_hora_fin_real = models.DateTimeField(blank=True, null=True)
    bus = models.ForeignKey(Autobus, on_delete=models.CASCADE, db_column="id_bus")
    chofer = models.ForeignKey(Chofer, on_delete=models.CASCADE, db_column="legajo_chofer")
    recorrido = models.ForeignKey(Recorrido, on_delete=models.CASCADE, db_column="id_recorrido")
    # Posición informada por el chofer: índice (0 = primera parada) dentro
    # de las paradas del recorrido ordenadas, y hora en que llegó a ella.
    parada_actual = models.PositiveSmallIntegerField(
        blank=True, null=True, verbose_name="Parada actual",
        help_text="Número de orden (desde 0) de la parada donde está el bus.",
    )
    llegada_parada = models.DateTimeField(
        blank=True, null=True, verbose_name="Llegada a la parada actual",
    )

    @property
    def duracion_minutos(self):
        if self.fecha_hora_inicio_real and self.fecha_hora_fin_real:
            return int((self.fecha_hora_fin_real - self.fecha_hora_inicio_real).total_seconds() // 60)
        return None

    @property
    def demora_minutos(self):
        """Minutos entre la hora programada y el inicio real (negativo = salió antes)."""
        if self.fecha_hora_inicio_real:
            return int((self.fecha_hora_inicio_real - self.fecha_hora_inicio_programada).total_seconds() // 60)
        return None

    @property
    def finalizado(self):
        return self.estado == "FINALIZADO" or self.fecha_hora_fin_real is not None


    def iniciar(self):
        if self._state.adding:
            raise ValidationError(
                "El viaje debe estar registrado antes de iniciarse."
            )

        if self.estado != "PROGRAMADO":
            raise ValidationError(
                "Solo se pueden iniciar viajes programados."
            )

        if self.fecha_hora_inicio_real:
            raise ValidationError(
                "El viaje ya fue iniciado."
            )

        if self.bus.estado != "OPERATIVO" or self.bus.en_reparacion:
            raise ValidationError(
                "El autobús no está disponible para realizar el viaje."
            )

        if not self.chofer.activo:
            raise ValidationError(
                "El chofer asignado no está activo."
            )

        self.fecha_hora_inicio_real = timezone.now()
        self.estado = "EN_CURSO"
        # El bus sale desde la primera parada del recorrido
        self.parada_actual = 0
        self.llegada_parada = self.fecha_hora_inicio_real

        # Antes update_fields omitía actualizado_en; ahora los cambios de estado
        # también quedan reflejados en la fecha de modificación.
        self.save(
            update_fields=[
                "fecha_hora_inicio_real",
                "estado",
                "parada_actual",
                "llegada_parada",
                "actualizado_en",
            ]
        )



    def avanzar_parada(self):
        """El chofer informa que llegó a la siguiente parada del recorrido."""
        if self.estado != "EN_CURSO":
            raise ValidationError(
                "Solo se puede avanzar de parada en un viaje en curso."
            )

        cantidad = self.recorrido.paradas_asociadas.count()
        siguiente = (self.parada_actual or 0) + 1

        if siguiente >= cantidad:
            raise ValidationError(
                "El bus ya está en la última parada. Finalizá el viaje."
            )

        self.parada_actual = siguiente
        self.llegada_parada = timezone.now()
        self.save(
            update_fields=[
                "parada_actual",
                "llegada_parada",
                "actualizado_en",
            ]
        )

    def finalizar(self):
        if self._state.adding:
            raise ValidationError(
                "El viaje debe estar registrado antes de finalizarse."
            )

        if self.estado != "EN_CURSO":
            raise ValidationError(
                "Solo se pueden finalizar viajes en curso."
            )

        if not self.fecha_hora_inicio_real:
            raise ValidationError(
                "El viaje todavía no fue iniciado."
            )

        if self.fecha_hora_fin_real:
            raise ValidationError(
                "El viaje ya fue finalizado."
            )

        self.fecha_hora_fin_real = timezone.now()
        self.estado = "FINALIZADO"

        # Igual que al iniciar, se incluye la marca de auditoría en la edición parcial.
        self.save(
            update_fields=[
                "fecha_hora_fin_real",
                "estado",
                "actualizado_en",
            ]
        )



    def clean(self):
        errores = {}
        if self.fecha_hora_inicio_real and self.fecha_hora_fin_real \
                and self.fecha_hora_fin_real < self.fecha_hora_inicio_real:
            errores["fecha_hora_fin_real"] = "El fin del viaje no puede ser anterior al inicio."
        if self._state.adding and self.bus_id:
            if self.bus.estado != "OPERATIVO" or self.bus.en_reparacion:
                errores["bus"] = "El autobús no está disponible para realizar viajes."
        if self._state.adding and self.chofer_id and not self.chofer.activo:
            errores["chofer"] = "Este chofer no está activo y no puede asignarse a un viaje."
        if errores:
            raise ValidationError(errores)

    def __str__(self):
        return f"Viaje {self.id_viaje} - {self.recorrido}"

    class Meta:
        verbose_name = "Viaje"
        verbose_name_plural = "Viajes"
        ordering = ["-fecha_hora_inicio_programada"]


class Reparacion(ModeloBase):
    id_reparacion = models.AutoField(primary_key=True)
    bus = models.ForeignKey(Autobus, on_delete=models.CASCADE, db_column="id_bus", related_name="reparaciones")
    descripcion = models.TextField()
    fecha_inicio = models.DateTimeField()
    fecha_fin = models.DateTimeField(blank=True, null=True)
    costo = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)

    def clean(self):
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValidationError({"fecha_fin": "La fecha de fin no puede ser anterior a la fecha de inicio."})

    def __str__(self):
        return f"Reparación {self.id_reparacion} - {self.bus}"

    class Meta:
        verbose_name = "Reparación"
        verbose_name_plural = "Reparaciones"


# ---------------------------------------------------------------
# Galerías de imágenes: una parada o un atractivo puede tener varias fotos.
# La foto principal sigue siendo el campo `imagen` de cada modelo.
# ---------------------------------------------------------------
class ImagenParada(ModeloBase):
    id_imagen_parada = models.AutoField(primary_key=True)
    parada = models.ForeignKey(
        Parada, on_delete=models.CASCADE, db_column="id_parada", related_name="imagenes",
    )
    imagen = models.ImageField(upload_to="paradas/galeria/")

    def __str__(self):
        return f"Imagen de {self.parada}"

    class Meta:
        verbose_name = "Imagen de parada"
        verbose_name_plural = "Imágenes de paradas"
        ordering = ["creado_en"]


class ImagenAtractivo(ModeloBase):
    id_imagen_atractivo = models.AutoField(primary_key=True)
    atractivo = models.ForeignKey(
        Atractivo, on_delete=models.CASCADE, db_column="id_atractivo", related_name="imagenes",
    )
    imagen = models.ImageField(upload_to="atractivos/galeria/")

    def __str__(self):
        return f"Imagen de {self.atractivo}"

    class Meta:
        verbose_name = "Imagen de atractivo"
        verbose_name_plural = "Imágenes de atractivos"
        ordering = ["creado_en"]


# ---------------------------------------------------------------
# Compra de boletos por parte de los clientes
# ---------------------------------------------------------------
def _generar_codigo_boleto():
    return secrets.token_hex(5).upper()


ASIENTOS_DISPONIBLES = tuple(
    f"{columna}{fila}"
    for fila in range(1, 16)
    for columna in "ABCD"
)
class Compra(ModeloBase):
    id_compra = models.AutoField(primary_key=True)
    codigo = models.CharField(
        max_length=12, unique=True, editable=False, default=_generar_codigo_boleto,
        help_text="Código del boleto con el que el cliente consulta su compra.",
    )
    nombre_cliente = models.CharField(max_length=150)
    email = models.EmailField()
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="compras",
        verbose_name="Cuenta del cliente",
    )
    cantidad_pasajeros = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(10)],
    )
    asientos = models.JSONField(default=list, blank=True, verbose_name="Asientos")
    viaje = models.ForeignKey(
        Viaje, on_delete=models.PROTECT, db_column="id_viaje", related_name="compras",
    )

    @property
    def recorrido(self):
        return self.viaje.recorrido

    def clean(self):
        if self._state.adding and self.viaje_id and self.viaje.estado not in ("PROGRAMADO", "EN_CURSO"):
            raise ValidationError({"viaje": "Solo se pueden comprar boletos de viajes programados o en curso."})

    def __str__(self):
        return f"Boleto {self.codigo} - {self.nombre_cliente}"

    class Meta:
        verbose_name = "Compra"
        verbose_name_plural = "Compras"
        ordering = ["-creado_en"]