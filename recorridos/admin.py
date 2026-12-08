from django.contrib import admin
from .models import (
    Chofer, Autobus, Recorrido, Parada, Atractivo,
    RecorridoParada, ParadaAtractivo, Viaje, Reparacion,
    Compra, ImagenAtractivo, ImagenParada,
)


class RecorridoParadaInline(admin.TabularInline):
    model = RecorridoParada
    extra = 1
    ordering = ("orden",)


class ParadaAtractivoInline(admin.TabularInline):
    model = ParadaAtractivo
    extra = 1


class ImagenParadaInline(admin.TabularInline):
    model = ImagenParada
    extra = 1


class ImagenAtractivoInline(admin.TabularInline):
    model = ImagenAtractivo
    extra = 1


@admin.register(Chofer)
class ChoferAdmin(admin.ModelAdmin):
    list_display = ("legajo", "nombre", "apellido", "dni", "activo", "usuario")
    search_fields = ("nombre", "apellido")


@admin.register(Autobus)
class AutobusAdmin(admin.ModelAdmin):
    list_display = ("id_bus", "numero_unidad", "patente", "estado", "fecha_compra")
    list_filter = ("estado",)
    search_fields = ("patente", "numero_unidad")


@admin.register(Recorrido)
class RecorridoAdmin(admin.ModelAdmin):
    list_display = ("id_recorrido", "color", "frecuencia_minutos", "hora_inicio", "hora_fin", "duracion_aproximada")
    inlines = [RecorridoParadaInline]


@admin.register(Parada)
class ParadaAdmin(admin.ModelAdmin):
    list_display = ("id_parada", "nombre", "direccion")
    search_fields = ("nombre", "direccion")
    inlines = [ParadaAtractivoInline, ImagenParadaInline]


@admin.register(Atractivo)
class AtractivoAdmin(admin.ModelAdmin):
    list_display = ("id_atractivo", "nombre", "calificacion")
    list_filter = ("calificacion",)
    search_fields = ("nombre",)
    inlines = [ImagenAtractivoInline]


@admin.register(RecorridoParada)
class RecorridoParadaAdmin(admin.ModelAdmin):
    list_display = ("id_recorrido_parada", "recorrido", "parada", "orden")
    list_filter = ("recorrido",)


@admin.register(ParadaAtractivo)
class ParadaAtractivoAdmin(admin.ModelAdmin):
    list_display = ("id_parada_atractivo", "parada", "atractivo")


@admin.register(Viaje)
class ViajeAdmin(admin.ModelAdmin):
    list_display = (
        "id_viaje", "recorrido", "bus", "chofer",
        "fecha_hora_inicio_programada", "fecha_hora_inicio_real", "fecha_hora_fin_real",
    )
    list_filter = ("recorrido", "bus")


@admin.register(Reparacion)
class ReparacionAdmin(admin.ModelAdmin):
    list_display = ("id_reparacion", "bus", "fecha_inicio", "fecha_fin")
    list_filter = ("bus",)

@admin.register(Compra)
class CompraAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre_cliente", "email", "cantidad_pasajeros", "viaje", "creado_en")
    search_fields = ("codigo", "nombre_cliente", "email")
    readonly_fields = ("codigo",)
