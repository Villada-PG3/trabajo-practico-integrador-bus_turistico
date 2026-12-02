import re

from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q

from .models import (
    Atractivo,
    Autobus,
    Chofer,
    Parada,
    ParadaAtractivo,
    Recorrido,
    RecorridoParada,
    Reparacion,
    Viaje,
)
from .roles import CHOFER

# Antes: los formularios estaban repartidos en siete módulos pequeños, lo que
# dispersaba sus imports. Ahora se agrupan aquí y se conservan sus validaciones.


class AutobusForm(forms.ModelForm):
    class Meta:
        model = Autobus
        fields = [
            "patente",
            "numero_unidad",
            "fecha_compra",
            "estado",
        ]
        widgets = {
            "patente": forms.TextInput(attrs={"class": "form-control"}),
            "numero_unidad": forms.NumberInput(attrs={"class": "form-control"}),
            "fecha_compra": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "estado": forms.Select(attrs={"class": "form-select"}),
        }


class AtractivoForm(forms.ModelForm):
    class Meta:
        model = Atractivo
        fields = [
            "nombre",
            "descripcion",
            "imagen",
            "calificacion",
        ]
        labels = {
            "nombre": "Nombre del atractivo",
            "descripcion": "Descripción",
            "imagen": "Imagen del atractivo",
            "calificacion": "Calificación",
        }
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "descripcion": forms.Textarea(
                attrs={"class": "form-control", "rows": 4}
            ),
            "imagen": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "calificacion": forms.NumberInput(
                attrs={"class": "form-control", "min": "1", "max": "5"}
            ),
        }


class ParadaAtractivoForm(forms.ModelForm):
    class Meta:
        model = ParadaAtractivo
        fields = [
            "parada",
            "atractivo",
            "distancia_metros",
        ]
        labels = {
            "parada": "Parada turística",
            "atractivo": "Atractivo turístico",
            "distancia_metros": "Distancia desde la parada (metros)",
        }
        widgets = {
            "parada": forms.Select(attrs={"class": "form-select"}),
            "atractivo": forms.Select(attrs={"class": "form-select"}),
            "distancia_metros": forms.NumberInput(
                attrs={"class": "form-control", "min": "0"}
            ),
        }

    def clean(self):
        cleaned_data = super().clean()
        parada = cleaned_data.get("parada")
        atractivo = cleaned_data.get("atractivo")

        if parada and atractivo:
            asignaciones = ParadaAtractivo.objects.filter(
                parada=parada,
                atractivo=atractivo,
            )
            if self.instance.pk:
                asignaciones = asignaciones.exclude(pk=self.instance.pk)
            if asignaciones.exists():
                self.add_error(
                    "atractivo",
                    "Este atractivo ya está asociado a la parada seleccionada.",
                )

        return cleaned_data


class ChoferForm(forms.ModelForm):
    class Meta:
        model = Chofer
        fields = [
            "nombre",
            "apellido",
            "dni",
            "activo",
            "usuario",
        ]
        labels = {
            "nombre": "Nombre",
            "apellido": "Apellido",
            "dni": "DNI",
            "activo": "Chofer activo",
            "usuario": "Usuario del sistema",
        }
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "apellido": forms.TextInput(attrs={"class": "form-control"}),
            "dni": forms.TextInput(attrs={"class": "form-control"}),
            "activo": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "usuario": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        filtro = Q(groups__name=CHOFER)
        if self.instance.pk and self.instance.usuario_id:
            filtro |= Q(pk=self.instance.usuario_id)

        self.fields["usuario"].queryset = (
            get_user_model().objects.filter(filtro).distinct()
        )


class ParadaForm(forms.ModelForm):
    class Meta:
        model = Parada
        fields = [
            "nombre",
            "direccion",
            "descripcion",
            "imagen",
        ]
        labels = {
            "nombre": "Nombre de la parada",
            "direccion": "Dirección",
            "descripcion": "Descripción",
            "imagen": "Imagen de la parada",
        }
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "direccion": forms.TextInput(attrs={"class": "form-control"}),
            "descripcion": forms.Textarea(
                attrs={"class": "form-control", "rows": 4}
            ),
            "imagen": forms.ClearableFileInput(attrs={"class": "form-control"}),
        }


class RecorridoParadaForm(forms.ModelForm):
    class Meta:
        model = RecorridoParada
        fields = [
            "recorrido",
            "parada",
            "orden",
        ]
        labels = {
            "recorrido": "Recorrido turístico",
            "parada": "Parada",
            "orden": "Orden de la parada",
        }
        widgets = {
            "recorrido": forms.Select(attrs={"class": "form-select"}),
            "parada": forms.Select(attrs={"class": "form-select"}),
            "orden": forms.NumberInput(
                attrs={"class": "form-control", "min": "1"}
            ),
        }

    def clean(self):
        cleaned_data = super().clean()
        recorrido = cleaned_data.get("recorrido")
        parada = cleaned_data.get("parada")
        orden = cleaned_data.get("orden")

        if not recorrido:
            return cleaned_data

        asignaciones = RecorridoParada.objects.filter(recorrido=recorrido)
        if self.instance.pk:
            asignaciones = asignaciones.exclude(pk=self.instance.pk)
        if parada and asignaciones.filter(parada=parada).exists():
            self.add_error(
                "parada",
                "Esta parada ya pertenece al recorrido seleccionado.",
            )
        if orden is not None and asignaciones.filter(orden=orden).exists():
            self.add_error(
                "orden",
                "Ya existe una parada con ese número de orden en el recorrido.",
            )

        return cleaned_data


COLORES_VALIDOS = {
    "rojo": "Rojo",
    "azul": "Azul",
    "azul marino": "Azul Marino",
    "celeste": "Celeste",
    "verde": "Verde",
    "verde oscuro": "Verde Oscuro",
    "amarillo": "Amarillo",
    "naranja": "Naranja",
    "violeta": "Violeta",
    "morado": "Morado",
    "rosa": "Rosa",
    "fucsia": "Fucsia",
    "turquesa": "Turquesa",
    "bordo": "Bordó",
    "bordó": "Bordó",
    "marron": "Marrón",
    "marrón": "Marrón",
    "gris": "Gris",
    "negro": "Negro",
    "dorado": "Dorado",
}


class RecorridoForm(forms.ModelForm):
    class Meta:
        model = Recorrido
        fields = [
            "color",
            "color_hex",
            "descripcion",
            "frecuencia_minutos",
            "hora_inicio",
            "hora_fin",
            "duracion_aproximada",
        ]
        labels = {
            "color": "Color del recorrido",
            "color_hex": "Color hexadecimal",
            "descripcion": "Descripción",
            "frecuencia_minutos": "Frecuencia (minutos)",
            "hora_inicio": "Hora de inicio",
            "hora_fin": "Hora de finalización",
            "duracion_aproximada": "Duración aproximada (minutos)",
        }
        widgets = {
            "color": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "list": "lista-colores",
                    "autocomplete": "off",
                    "placeholder": "Escribí o elegí un color (ej: Rojo, Azul...)",
                }
            ),
            "color_hex": forms.TextInput(
                attrs={
                    "type": "color",
                    "class": "form-control form-control-color",
                    "title": "Elegí el tono del recorrido",
                }
            ),
            "descripcion": forms.Textarea(
                attrs={"class": "form-control", "rows": 4}
            ),
            "frecuencia_minutos": forms.NumberInput(
                attrs={"class": "form-control", "min": "1"}
            ),
            "hora_inicio": forms.TimeInput(
                attrs={"class": "form-control", "type": "time"},
                format="%H:%M",
            ),
            "hora_fin": forms.TimeInput(
                attrs={"class": "form-control", "type": "time"},
                format="%H:%M",
            ),
            "duracion_aproximada": forms.NumberInput(
                attrs={"class": "form-control", "min": "1"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["hora_inicio"].input_formats = ["%H:%M"]
        self.fields["hora_fin"].input_formats = ["%H:%M"]

    def clean_color(self):
        valor = self.cleaned_data["color"].strip().lower()
        if valor not in COLORES_VALIDOS:
            raise forms.ValidationError(
                "Elegí un color válido de la lista (ej: Rojo, Azul, Verde, Amarillo, Violeta)."
            )

        nombre_oficial = COLORES_VALIDOS[valor]
        ya_existe = (
            Recorrido.objects.filter(color__iexact=nombre_oficial)
            .exclude(pk=self.instance.pk)
            .exists()
        )
        if ya_existe:
            raise forms.ValidationError(
                f"Ya existe un recorrido con el color {nombre_oficial}. Elegí otro distinto."
            )

        return nombre_oficial

    def clean_color_hex(self):
        hex_val = self.cleaned_data["color_hex"].strip().lower()
        if not re.fullmatch(r"^#[0-9a-f]{6}$", hex_val):
            raise forms.ValidationError(
                "Seleccioná un código de color válido en la paleta."
            )

        hex_repetido = (
            Recorrido.objects.filter(color_hex__iexact=hex_val)
            .exclude(pk=self.instance.pk)
            .exists()
        )
        if hex_repetido:
            raise forms.ValidationError(
                "Ese tono exacto de la paleta ya está en uso en otro recorrido."
            )

        return hex_val

    def clean(self):
        cleaned_data = super().clean()
        hora_inicio = cleaned_data.get("hora_inicio")
        hora_fin = cleaned_data.get("hora_fin")

        if hora_inicio and hora_fin and hora_fin <= hora_inicio:
            self.add_error(
                "hora_fin",
                "La hora de finalización debe ser posterior a la de inicio.",
            )

        return cleaned_data


class ReparacionForm(forms.ModelForm):
    class Meta:
        model = Reparacion
        fields = [
            "bus",
            "descripcion",
            "fecha_inicio",
            "costo",
        ]
        labels = {
            "bus": "Autobús",
            "descripcion": "Descripción de la reparación",
            "fecha_inicio": "Fecha y hora de inicio",
            "costo": "Costo de la reparación",
        }
        widgets = {
            "bus": forms.Select(attrs={"class": "form-select"}),
            "descripcion": forms.Textarea(
                attrs={"class": "form-control", "rows": 4}
            ),
            "fecha_inicio": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "costo": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fecha_inicio"].input_formats = ["%Y-%m-%dT%H:%M"]


class ViajeForm(forms.ModelForm):
    class Meta:
        model = Viaje
        fields = [
            "recorrido",
            "bus",
            "chofer",
            "fecha_hora_inicio_programada",
        ]
        labels = {
            "recorrido": "Recorrido",
            "bus": "Autobús",
            "chofer": "Chofer",
            "fecha_hora_inicio_programada": "Fecha y hora programada",
        }
        widgets = {
            "recorrido": forms.Select(attrs={"class": "form-select"}),
            "bus": forms.Select(attrs={"class": "form-select"}),
            "chofer": forms.Select(attrs={"class": "form-select"}),
            "fecha_hora_inicio_programada": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fecha_hora_inicio_programada"].input_formats = [
            "%Y-%m-%dT%H:%M"
        ]
