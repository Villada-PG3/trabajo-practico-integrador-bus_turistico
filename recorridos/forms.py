import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.password_validation import MinimumLengthValidator, validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from .models import (
    Atractivo,
    ASIENTOS_DISPONIBLES,
    Autobus,
    Chofer,
    Compra,
    ImagenAtractivo,
    ImagenParada,
    Parada,
    ParadaAtractivo,
    Recorrido,
    RecorridoParada,
    Reparacion,
    Viaje,
)
from .roles import CHOFER

# ---------------------------------------------------------------
# Carga de varias imágenes en un mismo campo
# (patrón de la documentación de Django para subir múltiples archivos)
# ---------------------------------------------------------------
class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"class": "form-control", "accept": "image/*"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        if isinstance(data, (list, tuple)):
            return [super(MultipleImageField, self).clean(d, initial) for d in data]
        return [super().clean(data, initial)] if data else []


class GaleriaFormMixin:
    """
    Agrega a un ModelForm el campo `imagenes` (varias fotos a la vez) y
    `eliminar_imagenes` (casillas para quitar fotos ya cargadas).
    Cada form indica el modelo de imagen y el nombre de su FK.
    """
    modelo_imagen = None
    campo_relacion = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["imagenes"] = MultipleImageField(
            required=False,
            label="Galería de imágenes",
            help_text="Podés seleccionar varias fotos a la vez (Ctrl o Shift al elegir).",
        )
        if self.instance.pk:
            existentes = self.instance.imagenes.all()
            if existentes:
                self.fields["eliminar_imagenes"] = forms.ModelMultipleChoiceField(
                    queryset=existentes,
                    required=False,
                    label="Quitar imágenes de la galería",
                    widget=forms.CheckboxSelectMultiple,
                )
                self.fields["eliminar_imagenes"].label_from_instance = (
                    lambda img: img.imagen.name.rsplit("/", 1)[-1]
                )

    def save(self, commit=True):
        objeto = super().save(commit=commit)
        if commit:
            self.guardar_galeria(objeto)
        return objeto

    def guardar_galeria(self, objeto):
        for imagen in self.cleaned_data.get("eliminar_imagenes") or []:
            imagen.imagen.delete(save=False)
            imagen.delete()
        for archivo in self.cleaned_data.get("imagenes") or []:
            self.modelo_imagen.objects.create(**{self.campo_relacion: objeto, "imagen": archivo})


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


class AtractivoForm(GaleriaFormMixin, forms.ModelForm):
    modelo_imagen = ImagenAtractivo
    campo_relacion = "atractivo"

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
            "imagen": "Imagen principal del atractivo",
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


class ParadaForm(GaleriaFormMixin, forms.ModelForm):
    modelo_imagen = ImagenParada
    campo_relacion = "parada"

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
            "imagen": "Imagen principal de la parada",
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


# ---------------------------------------------------------------
# Sitio público: mapa y compra de boletos
# ---------------------------------------------------------------
class MapaFiltroForm(forms.Form):
    recorridos = forms.ModelMultipleChoiceField(
        queryset=Recorrido.objects.all(),
        required=False,
        label="Recorridos a mostrar",
        widget=forms.CheckboxSelectMultiple,
        help_text="Si no elegís ninguno, se muestran todos.",
    )
    atractivos = forms.ModelMultipleChoiceField(
        queryset=Atractivo.objects.order_by("-calificacion", "nombre"),
        required=False,
        label="¿Qué atractivos te gustaría ver?",
        widget=forms.CheckboxSelectMultiple,
    )


class CompraForm(forms.ModelForm):
    asientos = forms.MultipleChoiceField(
        choices=[(asiento, asiento) for asiento in ASIENTOS_DISPONIBLES],
        required=True,
        label="Asientos",
        widget=forms.CheckboxSelectMultiple(attrs={"class": "bt-seat-checkbox"}),
    )

    class Meta:
        model = Compra
        fields = [
            "viaje",
            "nombre_cliente",
            "email",
            "cantidad_pasajeros",
            "asientos",
        ]
        labels = {
            "viaje": "Salida",
            "nombre_cliente": "Nombre y apellido",
            "email": "Correo electrónico",
            "cantidad_pasajeros": "Cantidad de pasajeros",
        }
        widgets = {
            "viaje": forms.Select(attrs={"class": "form-select"}),
            "nombre_cliente": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "cantidad_pasajeros": forms.NumberInput(
                attrs={"class": "form-control", "min": "1", "max": "10"}
            ),
        }

    def __init__(self, *args, recorrido=None, **kwargs):
        super().__init__(*args, **kwargs)
        viajes = Viaje.objects.filter(
            estado__in=["PROGRAMADO", "EN_CURSO"]
        ).select_related("bus").order_by("fecha_hora_inicio_programada")
        if recorrido is not None:
            viajes = viajes.filter(recorrido=recorrido)
        self.fields["viaje"].queryset = viajes
        self.fields["viaje"].label_from_instance = lambda v: (
            f"{timezone.localtime(v.fecha_hora_inicio_programada):%d/%m/%Y %H:%M} hs"
            f" · Unidad {v.bus.numero_unidad} · {v.get_estado_display()}"
        )

    def clean(self):
        cleaned_data = super().clean()
        viaje = cleaned_data.get("viaje")
        asientos = cleaned_data.get("asientos", [])
        cantidad = cleaned_data.get("cantidad_pasajeros")

        if len(set(asientos)) != len(asientos):
            self.add_error("asientos", "No se puede elegir un mismo asiento más de una vez.")

        if cantidad is not None and len(asientos) != cantidad:
            self.add_error(
                "asientos",
                f"Elegí exactamente {cantidad} asiento(s), uno por pasajero.",
            )

        if viaje:
            ocupados = set(viaje.recorrido.asientos_reservados)
            for asientos_compra in Compra.objects.filter(viaje=viaje).values_list(
                "asientos", flat=True
            ):
                ocupados.update(asientos_compra)
            elegidos_ocupados = sorted(set(asientos) & ocupados)
            if elegidos_ocupados:
                self.add_error(
                    "asientos",
                    "Estos asientos ya están ocupados: "
                    + ", ".join(elegidos_ocupados)
                    + ".",
                )

        return cleaned_data


class RegistroClienteForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}),
    )
    first_name = forms.CharField(
        required=True,
        label="Nombre",
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "given-name"}),
    )
    last_name = forms.CharField(
        required=True,
        label="Apellido",
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "family-name"}),
    )

    class Meta:
        model = get_user_model()
        fields = ("username", "first_name", "last_name", "email")
        labels = {"username": "Nombre de usuario"}
        widgets = {
            "username": forms.TextInput(
                attrs={"class": "form-control", "autocomplete": "username"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = ""
        self.fields["password1"].label = "Contraseña"
        self.fields["password1"].widget.attrs["class"] = "form-control"
        self.fields["password1"].widget.attrs["autocomplete"] = "new-password"
        self.fields["password1"].help_text = ""
        self.fields["password2"].label = "Confirmar contraseña"
        self.fields["password2"].widget.attrs["class"] = "form-control"
        self.fields["password2"].widget.attrs["autocomplete"] = "new-password"
        self.fields["password2"].help_text = ""

    def clean_password2(self):
        password2 = self.cleaned_data.get("password2")
        if password2 and password2 == self.cleaned_data.get("password1"):
            try:
                validate_password(
                    password2,
                    self.instance,
                    password_validators=[MinimumLengthValidator()],
                )
            except ValidationError as error:
                self.add_error("password2", error)
        return password2

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Ya existe una cuenta registrada con este correo electrónico."
            )
        return email