import datetime
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import ValidationError
from django.db.models import (
    Avg, Count, DurationField, ExpressionWrapper, F, Prefetch, Q,
)
from django.http import JsonResponse
from django.shortcuts import redirect, get_object_or_404
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import (
    CreateView,
    UpdateView,
    DeleteView,
    DetailView,
    FormView,
    ListView,
    TemplateView,
)

# Antes cada grupo de formularios se importaba desde un módulo distinto;
# ahora todos se importan desde forms.py tras consolidar sus definiciones.
from .forms import (
    AtractivoForm,
    AutobusForm,
    ChoferForm,
    CompraForm,
    MapaFiltroForm,
    ParadaAtractivoForm,
    ParadaForm,
    RegistroClienteForm,
    RecorridoForm,
    RecorridoParadaForm,
    ReparacionForm,
    ViajeForm,
)
from .models import (
    Atractivo, Autobus, Chofer, Compra, Parada, ParadaAtractivo, Recorrido,
    RecorridoParada, Reparacion, Viaje,
)
from .roles import puede, roles_de, viajes_visibles
from .mapa import (
    buses_del_recorrido, construir_mapa, construir_mapa_general, posicion_bus,
    recomendar_recorridos,
)
from django.utils import timezone


# ---------------------------------------------------------------
# Mixins reutilizables
# ---------------------------------------------------------------

class BusquedaMixin:
    """Filtra los resultados utilizando el parametro GET ?q=."""

    campos_busqueda = ()

    def get_queryset(self):
        queryset = super().get_queryset()
        texto = self.request.GET.get("q", "").strip()

        if texto and self.campos_busqueda:
            filtro = Q()

            for campo in self.campos_busqueda:
                filtro |= Q(**{f"{campo}__icontains": texto})

            queryset = queryset.filter(filtro).distinct()

        return queryset


class RolRequeridoMixin(UserPassesTestMixin):
    login_url = reverse_lazy("admin_login")

    def test_func(self):
        nombre_url = self.request.resolver_match.url_name
        return puede(self.request.user, nombre_url)

    def handle_no_permission(self):
        if roles_de(self.request.user):
            messages.error(
                self.request,
                "No tenés permiso para acceder a esa sección."
            )
            return redirect("admin_dashboard")

        if self.request.user.is_authenticated:
            messages.error(
                self.request,
                "Tu usuario no tiene un rol asignado. "
                "Pedile al administrador que te asigne uno."
            )

        return redirect(self.login_url)


# ---------------------------------------------------------------
# Parte publica
# ---------------------------------------------------------------

class HomeView(TemplateView):
    template_name = "public/home.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        # Antes la portada mostraba nombres de paradas fijos; ahora obtiene
        # un recorrido real y sus paradas ordenadas desde la base de datos.
        # Como el modelo no marca recorridos destacados, se usa el primero de Meta.ordering.
        recorrido = (
            Recorrido.objects.prefetch_related(_paradas_ordenadas()).first()
        )
        paradas = list(recorrido.paradas_asociadas.all()) if recorrido else []
        contexto.update(
            recorrido_destacado=recorrido,
            primera_parada=paradas[0] if paradas else None,
            ultima_parada=paradas[-1] if paradas else None,
        )
        return contexto


class NosotrosView(TemplateView):
    template_name = "public/nosotros.html"


def _paradas_ordenadas():
    return Prefetch(
        "paradas_asociadas",
        queryset=RecorridoParada.objects.select_related(
            "parada"
        ).order_by("orden"),
    )


class RecorridoListView(BusquedaMixin, ListView):
    model = Recorrido
    template_name = "public/recorridos_list.html"
    context_object_name = "recorridos"
    campos_busqueda = (
        "color",
        "descripcion",
        "paradas_asociadas__parada__nombre",
        "paradas_asociadas__parada__direccion",
    )

    def get_queryset(self):
        return super().get_queryset().prefetch_related(
            _paradas_ordenadas()
        )

class RecorridoDetailView(DetailView):
    model = Recorrido
    template_name = "public/recorrido_detail.html"
    context_object_name = "recorrido"

    def get_queryset(self):
        paradas = (
            RecorridoParada.objects
            .select_related("parada")
            .prefetch_related("parada__atractivos")
            .order_by("orden")
        )
        return super().get_queryset().prefetch_related(
            Prefetch("paradas_asociadas", queryset=paradas)
        )

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        # DetailView ya agrega "recorrido"; "mapa" son coordenadas y etiquetas
        # derivadas de ese objeto para la plantilla public/_mapa_recorrido.html.
        contexto["mapa"] = construir_mapa(self.object)
        # Buses en circulación del recorrido y la parada en la que está cada uno
        buses = buses_del_recorrido(
            self.object, list(self.object.paradas_asociadas.all())
        )
        contexto["buses"] = buses
        contexto["paradas_con_bus"] = {b["parada_actual"] for b in buses}
        return contexto


class ParadaListView(BusquedaMixin, ListView):
    model = Parada
    template_name = "public/paradas_list.html"
    context_object_name = "paradas"
    campos_busqueda = ("nombre", "direccion", "descripcion")

    def get_queryset(self):
        return super().get_queryset().prefetch_related(
            Prefetch(
                "recorridos_asociados",
                queryset=RecorridoParada.objects.select_related("recorrido")
                .order_by("recorrido__color", "orden"),
            )
        )


class ParadaDetailView(DetailView):
    model = Parada
    template_name = "public/parada_detail.html"
    context_object_name = "parada"

    def get_queryset(self):
        return super().get_queryset().prefetch_related(
            "atractivos",
            "imagenes",
            Prefetch(
                "recorridos_asociados",
                queryset=RecorridoParada.objects.select_related("recorrido")
                .order_by("recorrido__color", "orden"),
            ),
        )


class AtractivoListView(BusquedaMixin, ListView):
    model = Atractivo
    template_name = "public/atractivos_list.html"
    context_object_name = "atractivos"
    campos_busqueda = ("nombre", "descripcion")

    def get_queryset(self):
        return super().get_queryset().order_by(
            "-calificacion", "nombre"
        )


class AtractivoDetailView(DetailView):
    model = Atractivo
    template_name = "public/atractivo_detail.html"
    context_object_name = "atractivo"

    def get_queryset(self):
        return super().get_queryset().prefetch_related(
            "paradas", "imagenes"
        )


# ---------------------------------------------------------------
# Mapa general, recomendacion y compra de boletos
# ---------------------------------------------------------------

class MapaView(TemplateView):
    """
    Muestra los recorridos con sus paradas y los buses en circulacion.
    Con ?recorridos= se filtran los recorridos a ver y con ?atractivos=
    se recomienda el recorrido que mejor cubre esos atractivos.
    """
    template_name = "public/mapa.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        form = MapaFiltroForm(self.request.GET or None)

        elegidos_recorridos, elegidos_atractivos = [], []
        if form.is_valid():
            elegidos_recorridos = list(form.cleaned_data["recorridos"])
            elegidos_atractivos = list(form.cleaned_data["atractivos"])

        recorridos = Recorrido.objects.prefetch_related(
            Prefetch(
                "paradas_asociadas",
                queryset=RecorridoParada.objects.select_related("parada")
                .prefetch_related("parada__atractivos").order_by("orden"),
            )
        )
        if elegidos_recorridos:
            recorridos = recorridos.filter(pk__in=[r.pk for r in elegidos_recorridos])

        recomendaciones = recomendar_recorridos(elegidos_atractivos)

        contexto.update(
            form=form,
            mapa=construir_mapa_general(recorridos, elegidos_atractivos),
            atractivos_elegidos=elegidos_atractivos,
            recomendacion=recomendaciones[0] if recomendaciones else None,
            alternativas=recomendaciones[1:4],
        )
        return contexto


class CompraCreateView(LoginRequiredMixin, CreateView):
    """El cliente compra un boleto para una salida del recorrido."""
    model = Compra
    form_class = CompraForm
    template_name = "public/compra_form.html"
    login_url = reverse_lazy("cliente_login")

    def dispatch(self, request, *args, **kwargs):
        self.recorrido = get_object_or_404(Recorrido, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["recorrido"] = self.recorrido
        return kwargs

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["recorrido"] = self.recorrido
        viajes = contexto["form"].fields["viaje"].queryset
        ocupados_por_viaje = {
            str(viaje.pk): set(viaje.recorrido.asientos_reservados)
            for viaje in viajes.select_related("recorrido")
        }
        for viaje_id, asientos in Compra.objects.filter(
            viaje__in=viajes
        ).values_list("viaje_id", "asientos"):
            ocupados_por_viaje[str(viaje_id)].update(asientos)
        contexto["ocupados_por_viaje"] = {
            viaje_id: sorted(asientos)
            for viaje_id, asientos in ocupados_por_viaje.items()
        }
        return contexto

    def get_initial(self):
        initial = super().get_initial()
        usuario = self.request.user
        initial.update(
            nombre_cliente=usuario.get_full_name() or usuario.get_username(),
            email=usuario.email,
        )
        return initial

    def form_valid(self, form):
        form.instance.usuario = self.request.user
        messages.success(
            self.request,
            "¡Compra realizada! Guardá el código de tu boleto para consultarlo después."
        )
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("boleto_detail", args=[self.object.codigo])


class ClienteLoginView(LoginView):
    template_name = "public/cliente_login.html"
    next_page = reverse_lazy("mis_boletos")
    redirect_authenticated_user = True


class RegistroClienteView(FormView):
    template_name = "public/cliente_registro.html"
    form_class = RegistroClienteForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("mis_boletos")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto["next"] = self.request.GET.get("next") or self.request.POST.get("next", "")
        return contexto

    def form_valid(self, form):
        usuario = form.save()
        login(self.request, usuario)
        messages.success(self.request, "Tu cuenta fue creada. ¡Ya podés reservar!")
        destino = self.request.POST.get("next") or self.request.GET.get("next", "")
        if not url_has_allowed_host_and_scheme(
            destino,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            destino = reverse_lazy("mis_boletos")
        return redirect(destino)


class ClienteLogoutView(LogoutView):
    next_page = reverse_lazy("home")


class MisBoletosView(LoginRequiredMixin, ListView):
    model = Compra
    template_name = "public/mis_boletos.html"
    context_object_name = "compras"
    login_url = reverse_lazy("cliente_login")

    def get_queryset(self):
        return Compra.objects.filter(usuario=self.request.user).select_related(
            "viaje__recorrido", "viaje__bus"
        )


class BoletoBuscarView(View):
    """Formulario simple para que el cliente busque su boleto por codigo."""

    def get(self, request):
        codigo = request.GET.get("codigo", "").strip().upper()
        if codigo:
            if Compra.objects.filter(codigo=codigo).exists():
                return redirect("boleto_detail", codigo=codigo)
            messages.error(request, "No encontramos un boleto con ese código.")
        return redirect("mapa")


class MapaBusesView(View):
    """
    Posicion actual de los buses en curso, en JSON (para el mapa en vivo).
    Con ?recorrido=<id> devuelve solo los de ese recorrido.
    """

    def get(self, request):
        recorridos = Recorrido.objects.prefetch_related(
            Prefetch(
                "paradas_asociadas",
                queryset=RecorridoParada.objects.select_related("parada").order_by("orden"),
            )
        )
        id_recorrido = request.GET.get("recorrido", "")
        if id_recorrido.isdigit():
            recorridos = recorridos.filter(pk=id_recorrido)
        buses = []
        for recorrido in recorridos:
            buses += buses_del_recorrido(recorrido, list(recorrido.paradas_asociadas.all()))
        return JsonResponse({"buses": buses})


class BoletoMixin:
    model = Compra
    slug_field = "codigo"
    slug_url_kwarg = "codigo"
    context_object_name = "compra"

    def get_queryset(self):
        return Compra.objects.select_related(
            "viaje__bus", "viaje__recorrido", "viaje__chofer"
        )

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        recorrido = Recorrido.objects.prefetch_related(
            Prefetch(
                "paradas_asociadas",
                queryset=RecorridoParada.objects.select_related("parada")
                .prefetch_related("parada__atractivos").order_by("orden"),
            )
        ).get(pk=self.object.viaje.recorrido_id)
        mapa = construir_mapa(recorrido)
        bus = posicion_bus(
            self.object.viaje, list(recorrido.paradas_asociadas.all())
        )
        contexto.update(
            recorrido=recorrido,
            mapa=mapa,
            bus=bus,
            buses=[bus] if bus else [],
            paradas_con_bus={bus["parada_actual"]} if bus else set(),
        )
        return contexto


class BoletoDetailView(BoletoMixin, DetailView):
    """Boleto del cliente: mapa del recorrido con la ubicacion de su bus."""
    template_name = "public/boleto_detail.html"


class BoletoMapaPdfView(BoletoMixin, DetailView):
    """
    Version para imprimir del mapa del boleto. Se abre el dialogo de
    impresion del navegador, donde se elige "Guardar como PDF".
    """
    template_name = "public/boleto_pdf.html"


class BoletoUbicacionView(BoletoMixin, DetailView):
    """Devuelve en JSON la posicion actual del bus (se consulta cada 10 s)."""

    def render_to_response(self, context, **response_kwargs):
        return JsonResponse({"bus": context["bus"]})


# ---------------------------------------------------------------
# Panel administrativo
# ---------------------------------------------------------------

class PanelAuthenticationForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)

        if not roles_de(user):
            raise ValidationError(
                "Usuario o contraseña incorrectos.",
                code="sin_rol",
            )


class PanelLoginView(LoginView):
    template_name = "admin_panel/login.html"
    authentication_form = PanelAuthenticationForm
    next_page = reverse_lazy("admin_dashboard")

    def dispatch(self, request, *args, **kwargs):
            if roles_de(request.user):
                return redirect("admin_dashboard")

            return super().dispatch(request, *args, **kwargs)

    def form_invalid(self, form):
        messages.error(
            self.request,
            "Usuario o contraseña incorrectos."
        )
        return super().form_invalid(form)


class PanelLogoutView(LogoutView):
    next_page = reverse_lazy("admin_login")


class DashboardView(RolRequeridoMixin, TemplateView):
    template_name = "admin_panel/dashboard.html"

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)

        # Son totales agregados para las tarjetas del dashboard, no modelos
        # individuales; los permisos se agregan por el context processor.
        contexto.update(
            total_buses=Autobus.objects.count(),
            total_choferes=Chofer.objects.count(),
            total_recorridos=Recorrido.objects.count(),
            total_viajes=Viaje.objects.count(),
            reparaciones_abiertas=Reparacion.objects.filter(
                fecha_fin__isnull=True
            ).count(),
            total_paradas=Parada.objects.count(),
            total_atractivos=Atractivo.objects.count(),
        )

        return contexto


# ---------------------------------------------------------------
# Gestion de autobuses
# ---------------------------------------------------------------

class AutobusCreateView(RolRequeridoMixin, CreateView):
    model = Autobus
    form_class = AutobusForm
    template_name = "admin_panel/autobus_form.html"
    success_url = reverse_lazy("admin_dashboard")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Autobús registrado correctamente."
        )
        return super().form_valid(form)


class AutobusListView(RolRequeridoMixin, ListView):
    model = Autobus
    template_name = "admin_panel/autobus_list.html"
    context_object_name = "autobuses"

    # Antes se repetía Autobus.Meta.ordering; ahora ListView usa el orden del modelo.


class AutobusUpdateView(RolRequeridoMixin, UpdateView):
    model = Autobus
    form_class = AutobusForm
    template_name = "admin_panel/autobus_form.html"
    pk_url_kwarg = "pk"
    success_url = reverse_lazy("autobus_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Autobús actualizado correctamente."
        )
        return super().form_valid(form)


# ---------------------------------------------------------------
# Gestion de viajes
# ---------------------------------------------------------------

class ViajeListView(RolRequeridoMixin, ListView):
    model = Viaje
    template_name = "admin_panel/viaje_list.html"
    context_object_name = "viajes"

    def get_queryset(self):
        return viajes_visibles(self.request.user).order_by(
            "-fecha_hora_inicio_programada"
        )


class ViajeIniciarView(RolRequeridoMixin, View):

    def post(self, request, pk):
        viaje = get_object_or_404(viajes_visibles(request.user), pk=pk)

        try:
            viaje.iniciar()
            messages.success(
                request,
                "El viaje se inició correctamente."
            )
        except ValidationError as error:
            messages.error(
                request,
                "; ".join(error.messages)
            )

        return redirect("viaje_list")


class ViajeAvanzarParadaView(RolRequeridoMixin, View):
    """El chofer marca que el bus llegó a la siguiente parada."""

    def post(self, request, pk):
        viaje = get_object_or_404(viajes_visibles(request.user), pk=pk)

        try:
            viaje.avanzar_parada()
            messages.success(
                request,
                f"Viaje {viaje.pk}: el bus llegó a la parada {viaje.parada_actual + 1}."
            )
        except ValidationError as error:
            messages.error(
                request,
                "; ".join(error.messages)
            )

        return redirect("viaje_list")


class ViajeFinalizarView(RolRequeridoMixin, View):

    def post(self, request, pk):
        viaje = get_object_or_404(viajes_visibles(request.user), pk=pk)

        try:
            viaje.finalizar()
            messages.success(
                request,
                "El viaje finalizó correctamente."
            )
        except ValidationError as error:
            messages.error(
                request,
                "; ".join(error.messages)
            )
            return redirect("viaje_list")

        # Al finalizar el viaje se emite el ticket
        return redirect("viaje_ticket", pk=viaje.pk)


class ViajeTicketView(RolRequeridoMixin, DetailView):
    """Ticket del viaje: solo se puede ver cuando el viaje ya finalizó."""
    model = Viaje
    template_name = "admin_panel/viaje_ticket.html"
    context_object_name = "viaje"

    def get_queryset(self):
        return viajes_visibles(self.request.user)

    def get(self, request, *args, **kwargs):
        viaje = self.get_object()
        if not viaje.finalizado:
            messages.error(
                request,
                "El ticket solo está disponible cuando el viaje finalizó."
            )
            return redirect("viaje_list")
        return super().get(request, *args, **kwargs)

class ReporteDiarioView(RolRequeridoMixin, TemplateView):
    template_name = "admin_panel/reporte_diario.html"

    def get_fecha(self):
        texto = self.request.GET.get("fecha")
        if texto:
            try:
                return datetime.date.fromisoformat(texto)
            except ValueError:
                messages.error(
                    self.request,
                    "La fecha ingresada no es válida. Se muestra el día de hoy."
                )
        return timezone.localdate()

    @staticmethod
    def _a_minutos(intervalo):
        if intervalo is None:
            return None
        return round(intervalo.total_seconds() / 60, 1)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        fecha = self.get_fecha()

        dia = datetime.timedelta(days=1)
        inicio_dia = timezone.make_aware(
            datetime.datetime.combine(fecha, datetime.time.min)
        )
        fin_dia = timezone.make_aware(
            datetime.datetime.combine(fecha + dia, datetime.time.min)
        )

        viajes = (
            Viaje.objects
            .filter(
                fecha_hora_inicio_programada__gte=inicio_dia,
                fecha_hora_inicio_programada__lt=fin_dia,
            )
            .select_related("bus", "chofer", "recorrido")
            .order_by("fecha_hora_inicio_programada")
        )

        duracion = ExpressionWrapper(
            F("fecha_hora_fin_real") - F("fecha_hora_inicio_real"),
            output_field=DurationField(),
        )
        demora = ExpressionWrapper(
            F("fecha_hora_inicio_real") - F("fecha_hora_inicio_programada"),
            output_field=DurationField(),
        )

        resumen = viajes.aggregate(
            total=Count("pk"),
            finalizados=Count("pk", filter=Q(estado="FINALIZADO")),
            en_curso=Count("pk", filter=Q(estado="EN_CURSO")),
            programados=Count("pk", filter=Q(estado="PROGRAMADO")),
            cancelados=Count("pk", filter=Q(estado="CANCELADO")),
            promedio_duracion=Avg(
                duracion,
                filter=Q(
                    fecha_hora_inicio_real__isnull=False,
                    fecha_hora_fin_real__isnull=False,
                ),
            ),
            promedio_demora=Avg(
                demora, filter=Q(fecha_hora_inicio_real__isnull=False),
            ),
        )
        resumen["promedio_duracion"] = self._a_minutos(resumen["promedio_duracion"])
        resumen["promedio_demora"] = self._a_minutos(resumen["promedio_demora"])

        # "viajes" contiene instancias Viaje; "resumen" son agregados para
        # las métricas. Ambos, junto con las fechas, se muestran en el reporte.
        contexto.update(
            fecha=fecha,
            viajes=viajes,
            resumen=resumen,
            dia_anterior=(fecha - dia).isoformat(),
            dia_siguiente=(fecha + dia).isoformat(),
            es_hoy=(fecha == timezone.localdate()),
        )
        return contexto

class ViajeCreateView(RolRequeridoMixin, CreateView):
    model = Viaje
    form_class = ViajeForm
    template_name = "admin_panel/viaje_form.html"
    success_url = reverse_lazy("viaje_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Viaje programado correctamente."
        )
        return super().form_valid(form)



# ---------------------------------------------------------------
# Gestion de choferes
# ---------------------------------------------------------------

class ChoferListView(RolRequeridoMixin, ListView):
    model = Chofer
    template_name = "admin_panel/chofer_list.html"
    context_object_name = "choferes"

    # Antes se repetía Chofer.Meta.ordering; ahora ListView usa el orden del modelo.


class ChoferCreateView(RolRequeridoMixin, CreateView):
    model = Chofer
    form_class = ChoferForm
    template_name = "admin_panel/chofer_form.html"
    success_url = reverse_lazy("chofer_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Chofer registrado correctamente."
        )
        return super().form_valid(form)


class ChoferUpdateView(RolRequeridoMixin, UpdateView):
    model = Chofer
    form_class = ChoferForm
    template_name = "admin_panel/chofer_form.html"
    success_url = reverse_lazy("chofer_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Chofer actualizado correctamente."
        )
        return super().form_valid(form)

# ---------------------------------------------------------------
# Gestion de reparaciones
# ---------------------------------------------------------------

class ReparacionListView(RolRequeridoMixin, ListView):
    model = Reparacion
    template_name = "admin_panel/reparacion_list.html"
    context_object_name = "reparaciones"

    def get_queryset(self):
        return Reparacion.objects.select_related(
            "bus"
        ).order_by("-fecha_inicio")


class ReparacionCreateView(RolRequeridoMixin, CreateView):
    model = Reparacion
    form_class = ReparacionForm
    template_name = "admin_panel/reparacion_form.html"
    success_url = reverse_lazy("reparacion_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Reparación registrada correctamente."
        )
        return super().form_valid(form)

class ReparacionFinalizarView(RolRequeridoMixin, View):

    def post(self, request, pk):
        reparacion = get_object_or_404(Reparacion, pk=pk)

        if reparacion.fecha_fin is not None:
            messages.error(
                request,
                "Esta reparación ya está finalizada."
            )

        elif timezone.now() < reparacion.fecha_inicio:
            messages.error(
                request,
                "No se puede finalizar una reparación antes de su inicio."
            )

        else:
            reparacion.fecha_fin = timezone.now()
            # Antes la edición parcial no actualizaba la marca de auditoría.
            reparacion.save(update_fields=["fecha_fin", "actualizado_en"])

            messages.success(
                request,
                "Reparación finalizada correctamente."
            )

        return redirect("reparacion_list")

# ---------------------------------------------------------------
# Gestion de recorridos (panel administrativo)
# ---------------------------------------------------------------

class RecorridoListAdminView(RolRequeridoMixin, ListView):
    model = Recorrido
    template_name = "admin_panel/recorrido_list.html"
    context_object_name = "recorridos"

    # Antes se repetía Recorrido.Meta.ordering; ahora ListView usa el orden del modelo.


class RecorridoCreateView(RolRequeridoMixin, CreateView):
    model = Recorrido
    form_class = RecorridoForm
    template_name = "admin_panel/recorrido_form.html"
    success_url = reverse_lazy("recorrido_admin_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Recorrido registrado correctamente."
        )
        return super().form_valid(form)


class RecorridoUpdateView(RolRequeridoMixin, UpdateView):
    model = Recorrido
    form_class = RecorridoForm
    template_name = "admin_panel/recorrido_form.html"
    success_url = reverse_lazy("recorrido_admin_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Recorrido actualizado correctamente."
        )
        return super().form_valid(form)


# ---------------------------------------------------------------
# Gestion de paradas (panel administrativo)
# ---------------------------------------------------------------

class ParadaListAdminView(RolRequeridoMixin, ListView):
    model = Parada
    template_name = "admin_panel/parada_list.html"
    context_object_name = "paradas"

    # Antes se repetía Parada.Meta.ordering; ahora ListView usa el orden del modelo.


class ParadaCreateView(RolRequeridoMixin, CreateView):
    model = Parada
    form_class = ParadaForm
    template_name = "admin_panel/parada_form.html"
    success_url = reverse_lazy("parada_admin_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Parada registrada correctamente."
        )
        return super().form_valid(form)


class ParadaUpdateView(RolRequeridoMixin, UpdateView):
    model = Parada
    form_class = ParadaForm
    template_name = "admin_panel/parada_form.html"
    success_url = reverse_lazy("parada_admin_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Parada actualizada correctamente."
        )
        return super().form_valid(form)


class RecorridoParadaCreateView(RolRequeridoMixin, CreateView):
    model = RecorridoParada
    form_class = RecorridoParadaForm
    template_name = "admin_panel/recorrido_parada_form.html"
    success_url = reverse_lazy("recorrido_admin_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Parada asignada al recorrido correctamente."
        )
        return super().form_valid(form)

# ---------------------------------------------------------------
# Administracion de paradas asignadas a recorridos
# ---------------------------------------------------------------

class RecorridoParadaListView(RolRequeridoMixin, ListView):
    model = RecorridoParada
    template_name = "admin_panel/recorrido_parada_list.html"
    context_object_name = "asignaciones"

    def get_queryset(self):
        return RecorridoParada.objects.select_related(
            "recorrido", "parada"
        ).order_by("recorrido__color", "orden")


class RecorridoParadaUpdateView(RolRequeridoMixin, UpdateView):
    model = RecorridoParada
    form_class = RecorridoParadaForm
    template_name = "admin_panel/recorrido_parada_form.html"
    success_url = reverse_lazy("recorrido_parada_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Asignación de parada actualizada correctamente."
        )
        return super().form_valid(form)


class RecorridoParadaDeleteView(RolRequeridoMixin, DeleteView):
    model = RecorridoParada
    template_name = "admin_panel/recorrido_parada_confirm_delete.html"
    success_url = reverse_lazy("recorrido_parada_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Parada quitada del recorrido correctamente."
        )
        return super().form_valid(form)


# ---------------------------------------------------------------
# Gestion de atractivos turisticos (panel administrativo)
# ---------------------------------------------------------------

class AtractivoListAdminView(RolRequeridoMixin, ListView):
    model = Atractivo
    template_name = "admin_panel/atractivo_list.html"
    context_object_name = "atractivos"

    # Antes se repetía Atractivo.Meta.ordering; ahora ListView usa el orden del modelo.


class AtractivoCreateView(RolRequeridoMixin, CreateView):
    model = Atractivo
    form_class = AtractivoForm
    template_name = "admin_panel/atractivo_form.html"
    success_url = reverse_lazy("atractivo_admin_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Atractivo registrado correctamente."
        )
        return super().form_valid(form)


class AtractivoUpdateView(RolRequeridoMixin, UpdateView):
    model = Atractivo
    form_class = AtractivoForm
    template_name = "admin_panel/atractivo_form.html"
    success_url = reverse_lazy("atractivo_admin_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Atractivo actualizado correctamente."
        )
        return super().form_valid(form)


class ParadaAtractivoCreateView(RolRequeridoMixin, CreateView):
    model = ParadaAtractivo
    form_class = ParadaAtractivoForm
    template_name = "admin_panel/parada_atractivo_form.html"
    success_url = reverse_lazy("atractivo_admin_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Atractivo asociado a la parada correctamente."
        )
        return super().form_valid(form)


# Listar asociaciones entre paradas y atractivos

class ParadaAtractivoListView(RolRequeridoMixin, ListView):
    model = ParadaAtractivo
    template_name = "admin_panel/parada_atractivo_list.html"
    context_object_name = "asociaciones"

    def get_queryset(self):
        return ParadaAtractivo.objects.select_related(
            "parada", "atractivo"
        ).order_by("parada__nombre", "atractivo__nombre")


# Editar una asociacion existente

class ParadaAtractivoUpdateView(RolRequeridoMixin, UpdateView):
    model = ParadaAtractivo
    form_class = ParadaAtractivoForm
    template_name = "admin_panel/parada_atractivo_form.html"
    success_url = reverse_lazy("parada_atractivo_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Asociación actualizada correctamente."
        )
        return super().form_valid(form)


# Quitar una asociacion sin borrar la parada ni el atractivo

class ParadaAtractivoDeleteView(RolRequeridoMixin, DeleteView):
    model = ParadaAtractivo
    template_name = "admin_panel/parada_atractivo_confirm_delete.html"
    success_url = reverse_lazy("parada_atractivo_list")

    def form_valid(self, form):
        messages.success(
            self.request,
            "Asociación eliminada correctamente."
        )
        return super().form_valid(form)
