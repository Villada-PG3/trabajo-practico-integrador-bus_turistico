from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth.models import Group, User
from django.urls import reverse

# Antes faltaban imports usados por MapaRecorridoTests, provocando NameError;
# se importan aquí los modelos y utilidades que esas pruebas ejercitan.
from .mapa import ANCHO, ALTO, X_CENTRO, Y_ARRIBA, construir_mapa
from .models import (
    Atractivo,
    Autobus,
    ASIENTOS_DISPONIBLES,
    Chofer,
    Compra,
    Parada,
    ParadaAtractivo,
    Recorrido,
    RecorridoParada,
    Viaje,
)


class ViajeEstadoTests(TestCase):

    def setUp(self):
        # Datos de prueba
        self.bus = Autobus.objects.create(
            patente="TEST123",
            numero_unidad=999,
            fecha_compra=timezone.localdate(),
            estado="OPERATIVO"
        )

        self.chofer = Chofer.objects.create(
            nombre="Juan",
            apellido="Prueba",
            activo=True
        )

        self.recorrido = Recorrido.objects.create(
            color="Prueba",
            frecuencia_minutos=30,
            hora_inicio="08:00",
            hora_fin="18:00",
            duracion_aproximada=90
        )

        self.viaje = Viaje.objects.create(
            bus=self.bus,
            chofer=self.chofer,
            recorrido=self.recorrido,
            fecha_hora_inicio_programada=timezone.now()
            + timedelta(hours=1)
        )

    def test_iniciar_viaje(self):
        self.viaje.iniciar()

        self.viaje.refresh_from_db()

        self.assertEqual(self.viaje.estado, "EN_CURSO")
        self.assertIsNotNone(self.viaje.fecha_hora_inicio_real)

    def test_finalizar_viaje(self):
        self.viaje.iniciar()
        self.viaje.finalizar()

        self.viaje.refresh_from_db()

        self.assertEqual(self.viaje.estado, "FINALIZADO")
        self.assertIsNotNone(self.viaje.fecha_hora_fin_real)

    def test_no_iniciar_viaje_cancelado(self):
        self.viaje.estado = "CANCELADO"
        # La edición parcial también actualiza el timestamp heredado.
        self.viaje.save(update_fields=["estado", "actualizado_en"])

        with self.assertRaises(ValidationError):
            self.viaje.iniciar()

class ViajeTicketTests(TestCase):

    def setUp(self):
        bus = Autobus.objects.create(
            patente="TEST123", numero_unidad=7,
            fecha_compra=timezone.localdate(), estado="OPERATIVO",
        )
        chofer = Chofer.objects.create(nombre="Ana", apellido="Gómez", activo=True)
        recorrido = Recorrido.objects.create(
            color="Verde", frecuencia_minutos=30, hora_inicio="10:00",
            hora_fin="18:00", duracion_aproximada=90,
        )
        self.viaje = Viaje.objects.create(
            bus=bus, chofer=chofer, recorrido=recorrido,
            fecha_hora_inicio_programada=timezone.now() + timedelta(hours=1),
        )
        self.staff = User.objects.create_superuser("dueno", password="clave12345")
        self.url = reverse("viaje_ticket", args=[self.viaje.pk])

    def test_ticket_de_viaje_finalizado_muestra_los_datos(self):
        self.viaje.iniciar()
        self.viaje.finalizar()
        self.client.force_login(self.staff)

        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Recorrido Verde")
        self.assertContains(respuesta, "Gómez")
        self.assertContains(respuesta, str(self.viaje.chofer.legajo))

    def test_ticket_de_viaje_no_finalizado_redirige(self):
        self.client.force_login(self.staff)

        respuesta = self.client.get(self.url)

        self.assertRedirects(respuesta, reverse("viaje_list"))

    def test_ticket_requiere_staff(self):
        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("admin_login"), respuesta["Location"])

    def test_finalizar_redirige_al_ticket(self):
        self.viaje.iniciar()
        self.client.force_login(self.staff)

        respuesta = self.client.post(reverse("viaje_finalizar", args=[self.viaje.pk]))

        self.assertRedirects(respuesta, self.url)

class ReporteDiarioTests(TestCase):

    def setUp(self):
        self.bus = Autobus.objects.create(
            patente="TEST123", numero_unidad=7,
            fecha_compra=timezone.localdate(), estado="OPERATIVO",
        )
        self.chofer = Chofer.objects.create(nombre="Ana", apellido="Gómez", activo=True)
        self.recorrido = Recorrido.objects.create(
            color="Verde", frecuencia_minutos=30, hora_inicio="10:00",
            hora_fin="18:00", duracion_aproximada=90,
        )
        self.staff = User.objects.create_user("gerente", password="clave12345")
        self.staff.groups.add(Group.objects.get(name="Gerente de Operaciones"))
        self.url = reverse("reporte_diario")
        self.base = timezone.localtime().replace(hour=10, minute=0, second=0, microsecond=0)

    def crear_viaje(self, programado, demora=None, duracion=None, estado="PROGRAMADO"):
        inicio_real = programado + timedelta(minutes=demora) if demora is not None else None
        fin_real = inicio_real + timedelta(minutes=duracion) if duracion is not None else None
        return Viaje.objects.create(
            bus=self.bus, chofer=self.chofer, recorrido=self.recorrido,
            fecha_hora_inicio_programada=programado,
            fecha_hora_inicio_real=inicio_real,
            fecha_hora_fin_real=fin_real,
            estado=estado,
        )

    def test_reporte_requiere_staff(self):
        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("admin_login"), respuesta["Location"])

    def test_calcula_promedios_de_duracion_y_demora(self):
        self.crear_viaje(self.base, demora=10, duracion=60, estado="FINALIZADO")
        self.crear_viaje(self.base + timedelta(hours=1), demora=20, duracion=90, estado="FINALIZADO")
        # Programado: cuenta en el total pero no en los promedios
        self.crear_viaje(self.base + timedelta(hours=2))
        # Otro día: no debe aparecer
        self.crear_viaje(self.base + timedelta(days=1), demora=50, duracion=30, estado="FINALIZADO")
        self.client.force_login(self.staff)

        respuesta = self.client.get(self.url, {"fecha": self.base.date().isoformat()})

        resumen = respuesta.context["resumen"]
        self.assertEqual(resumen["total"], 3)
        self.assertEqual(resumen["finalizados"], 2)
        self.assertEqual(resumen["programados"], 1)
        self.assertEqual(resumen["promedio_duracion"], 75.0)
        self.assertEqual(resumen["promedio_demora"], 15.0)

    def test_dia_sin_viajes_no_tiene_promedios(self):
        self.client.force_login(self.staff)

        respuesta = self.client.get(self.url, {"fecha": self.base.date().isoformat()})

        resumen = respuesta.context["resumen"]
        self.assertEqual(resumen["total"], 0)
        self.assertIsNone(resumen["promedio_duracion"])
        self.assertIsNone(resumen["promedio_demora"])
        self.assertContains(respuesta, "No hay viajes programados")

    def test_fecha_invalida_muestra_hoy_con_aviso(self):
        self.client.force_login(self.staff)

        respuesta = self.client.get(self.url, {"fecha": "no-es-una-fecha"})

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["fecha"], timezone.localdate())
        self.assertContains(respuesta, "La fecha ingresada no es válida")


class RolesTests(TestCase):

    def setUp(self):
        self.bus = Autobus.objects.create(
            patente="TEST123", numero_unidad=7,
            fecha_compra=timezone.localdate(), estado="OPERATIVO",
        )
        self.recorrido = Recorrido.objects.create(
            color="Verde", frecuencia_minutos=30, hora_inicio="10:00",
            hora_fin="18:00", duracion_aproximada=90,
        )

        self.admin = User.objects.create_superuser("admin", password="clave12345")
        self.encargado = self.crear_usuario("encargado", "Encargado de Operaciones")
        self.gerente = self.crear_usuario("gerente", "Gerente de Operaciones")
        self.usuario_chofer = self.crear_usuario("ana", "Chofer")
        self.otro_usuario_chofer = self.crear_usuario("luis", "Chofer")
        self.sin_rol = User.objects.create_user("sinrol", password="clave12345")

        self.chofer = Chofer.objects.create(
            nombre="Ana", apellido="Gómez", usuario=self.usuario_chofer,
        )
        self.otro_chofer = Chofer.objects.create(
            nombre="Luis", apellido="Paz", usuario=self.otro_usuario_chofer,
        )
        self.viaje = self.crear_viaje(self.chofer)
        self.viaje_ajeno = self.crear_viaje(self.otro_chofer)

    def crear_usuario(self, nombre, rol):
        usuario = User.objects.create_user(nombre, password="clave12345")
        usuario.groups.add(Group.objects.get(name=rol))
        return usuario

    def crear_viaje(self, chofer):
        return Viaje.objects.create(
            bus=self.bus, chofer=chofer, recorrido=self.recorrido,
            fecha_hora_inicio_programada=timezone.now() + timedelta(hours=1),
        )

    def entrar_como(self, usuario):
        self.client.force_login(usuario)

    def test_los_grupos_de_roles_existen(self):
        for rol in ("Administrador", "Encargado de Operaciones", "Chofer", "Gerente de Operaciones"):
            self.assertTrue(Group.objects.filter(name=rol).exists(), rol)

    def test_administrador_accede_a_todo(self):
        self.entrar_como(self.admin)

        for nombre in ("admin_dashboard", "autobus_list", "recorrido_admin_list",
                       "viaje_list", "viaje_create", "reporte_diario"):
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)

    def test_encargado_gestiona_flota_y_programa_viajes(self):
        self.entrar_como(self.encargado)

        for nombre in ("autobus_list", "chofer_list", "reparacion_list",
                       "viaje_list", "viaje_create"):
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)

    def test_encargado_no_ve_reporte_ni_contenido_ni_inicia_viajes(self):
        self.entrar_como(self.encargado)

        for nombre in ("reporte_diario", "recorrido_admin_list", "parada_create"):
            respuesta = self.client.get(reverse(nombre))
            self.assertRedirects(respuesta, reverse("admin_dashboard"))

        respuesta = self.client.post(reverse("viaje_iniciar", args=[self.viaje.pk]))
        self.assertRedirects(respuesta, reverse("admin_dashboard"))
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.estado, "PROGRAMADO")

    def test_gerente_ve_reporte_y_viajes_pero_no_programa(self):
        self.entrar_como(self.gerente)

        self.assertEqual(self.client.get(reverse("reporte_diario")).status_code, 200)
        self.assertEqual(self.client.get(reverse("viaje_list")).status_code, 200)
        self.assertRedirects(
            self.client.get(reverse("viaje_create")), reverse("admin_dashboard"),
        )
        self.assertRedirects(
            self.client.get(reverse("autobus_list")), reverse("admin_dashboard"),
        )

    def test_chofer_solo_ve_sus_viajes(self):
        self.entrar_como(self.usuario_chofer)

        respuesta = self.client.get(reverse("viaje_list"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(list(respuesta.context["viajes"]), [self.viaje])

    def test_chofer_inicia_y_finaliza_su_viaje(self):
        self.entrar_como(self.usuario_chofer)

        self.client.post(reverse("viaje_iniciar", args=[self.viaje.pk]))
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.estado, "EN_CURSO")

        respuesta = self.client.post(reverse("viaje_finalizar", args=[self.viaje.pk]))
        self.assertRedirects(respuesta, reverse("viaje_ticket", args=[self.viaje.pk]))

    def test_chofer_no_puede_operar_viaje_ajeno(self):
        self.entrar_como(self.usuario_chofer)

        respuesta = self.client.post(reverse("viaje_iniciar", args=[self.viaje_ajeno.pk]))

        self.assertEqual(respuesta.status_code, 404)
        self.viaje_ajeno.refresh_from_db()
        self.assertEqual(self.viaje_ajeno.estado, "PROGRAMADO")

    def test_chofer_no_accede_a_flota_ni_reporte(self):
        self.entrar_como(self.usuario_chofer)

        for nombre in ("autobus_list", "reporte_diario", "viaje_create"):
            self.assertRedirects(
                self.client.get(reverse(nombre)), reverse("admin_dashboard"),
            )

    def test_usuario_sin_rol_no_puede_entrar(self):
        respuesta = self.client.post(
            reverse("admin_login"),
            {"username": "sinrol", "password": "clave12345"},
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_usuario_con_rol_inicia_sesion_sin_ser_staff(self):
        respuesta = self.client.post(
            reverse("admin_login"),
            {"username": "ana", "password": "clave12345"},
        )

        self.assertRedirects(respuesta, reverse("admin_dashboard"))

    def test_dashboard_muestra_solo_las_secciones_del_rol(self):
        self.entrar_como(self.usuario_chofer)

        html = self.client.get(reverse("admin_dashboard")).content.decode()

        self.assertIn(reverse("viaje_list"), html)
        self.assertNotIn(reverse("autobus_list"), html)
        self.assertNotIn(reverse("reporte_diario"), html)

class MapaRecorridoTests(TestCase):

    def setUp(self):
        self.verde = self.crear_recorrido("Verde", "#16a34a")
        self.azul = self.crear_recorrido("Azul", "#2563eb")

        self.paradas = [
            Parada.objects.create(nombre=f"Parada {i}", direccion=f"Calle {i}")
            for i in range(1, 6)
        ]
        for orden, parada in enumerate(self.paradas, start=1):
            RecorridoParada.objects.create(
                recorrido=self.verde, parada=parada, orden=orden,
            )

        # La parada 3 es compartida con el recorrido azul
        RecorridoParada.objects.create(
            recorrido=self.azul, parada=self.paradas[2], orden=1,
        )

        self.atractivo = Atractivo.objects.create(nombre="Planetario", calificacion=4)
        ParadaAtractivo.objects.create(parada=self.paradas[0], atractivo=self.atractivo)

    def crear_recorrido(self, color, color_hex):
        return Recorrido.objects.create(
            color=color, color_hex=color_hex, frecuencia_minutos=30,
            hora_inicio="10:00", hora_fin="18:50", duracion_aproximada=90,
        )

    def test_hay_un_punto_por_parada_y_el_primero_esta_arriba_al_centro(self):
        mapa = construir_mapa(self.verde)

        self.assertEqual(len(mapa["puntos"]), 5)
        self.assertEqual(len(mapa["datos"]), 5)
        self.assertEqual(mapa["puntos"][0]["x"], X_CENTRO)
        self.assertEqual(mapa["puntos"][0]["y"], Y_ARRIBA)

    def test_todas_las_paradas_quedan_dentro_del_mapa(self):
        mapa = construir_mapa(self.verde)

        for punto in mapa["puntos"]:
            self.assertTrue(0 < punto["x"] < ANCHO)
            self.assertTrue(0 < punto["y"] < ALTO)
            self.assertTrue(0 < punto["lx"] < ANCHO)
            self.assertTrue(0 < punto["ly"] < ALTO)

    def test_las_paradas_compartidas_se_marcan_como_conexion(self):
        mapa = construir_mapa(self.verde)

        conexiones = [p["conexion"] for p in mapa["puntos"]]
        self.assertEqual(conexiones, [False, False, True, False, False])
        self.assertEqual(mapa["datos"][2]["otros_recorridos"], ["Recorrido Azul"])
        self.assertIn("(Conexión)", mapa["puntos"][2]["etiqueta"])

    def test_los_datos_incluyen_los_atractivos_de_la_parada(self):
        mapa = construir_mapa(self.verde)

        atractivos = mapa["datos"][0]["atractivos"]
        self.assertEqual([a["nombre"] for a in atractivos], ["Planetario"])
        self.assertEqual(atractivos[0]["estrellas"], "★★★★☆")
        self.assertEqual(mapa["datos"][1]["atractivos"], [])

    def test_el_detalle_dibuja_el_mapa(self):
        respuesta = self.client.get(reverse("recorrido_detail", args=[self.verde.pk]))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'class="bt-mapa-parada', count=5)
        self.assertContains(respuesta, 'id="datos-mapa"')
        self.assertContains(respuesta, "mapa_recorrido.js")

    def test_las_coordenadas_se_escriben_con_punto_decimal(self):
        respuesta = self.client.get(reverse("recorrido_detail", args=[self.verde.pk]))

        self.assertContains(respuesta, 'cx="500.0"')

    def test_recorrido_sin_paradas_muestra_un_aviso(self):
        vacio = self.crear_recorrido("Rojo", "#dc2626")

        respuesta = self.client.get(reverse("recorrido_detail", args=[vacio.pk]))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "todavía no tiene paradas para mostrar")

class MapaClienteTests(TestCase):
    """Mapa general, recomendación de recorridos, boletos y galerías."""

    def setUp(self):
        self.museo = Atractivo.objects.create(nombre="Museo", calificacion=5)
        self.plaza = Atractivo.objects.create(nombre="Plaza", calificacion=4)
        self.estadio = Atractivo.objects.create(nombre="Estadio", calificacion=3)

        p1 = Parada.objects.create(nombre="Centro", direccion="Calle 1")
        p2 = Parada.objects.create(nombre="Puerto", direccion="Calle 2")
        p3 = Parada.objects.create(nombre="Barrio", direccion="Calle 3")
        ParadaAtractivo.objects.create(parada=p1, atractivo=self.museo)
        ParadaAtractivo.objects.create(parada=p2, atractivo=self.plaza)
        ParadaAtractivo.objects.create(parada=p3, atractivo=self.estadio)

        self.rojo = Recorrido.objects.create(
            color="Rojo", color_hex="#ff0000", hora_inicio="08:00",
            hora_fin="18:00", duracion_aproximada=60,
        )
        self.azul = Recorrido.objects.create(
            color="Azul", color_hex="#0000ff", hora_inicio="08:00",
            hora_fin="18:00", duracion_aproximada=90,
        )
        RecorridoParada.objects.create(recorrido=self.rojo, parada=p1, orden=1)
        RecorridoParada.objects.create(recorrido=self.rojo, parada=p2, orden=2)
        RecorridoParada.objects.create(recorrido=self.azul, parada=p3, orden=1)

        bus = Autobus.objects.create(patente="AA1", numero_unidad=7, fecha_compra=timezone.localdate())
        chofer = Chofer.objects.create(nombre="Ana", apellido="Paz")
        self.viaje = Viaje.objects.create(
            bus=bus, chofer=chofer, recorrido=self.rojo,
            fecha_hora_inicio_programada=timezone.now(),
        )

    def test_recomienda_el_recorrido_con_mas_atractivos(self):
        url = reverse("mapa") + f"?atractivos={self.museo.pk}&atractivos={self.plaza.pk}"
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 200)
        recomendacion = respuesta.context["recomendacion"]
        self.assertEqual(recomendacion["recorrido"], self.rojo)
        self.assertTrue(recomendacion["completo"])

    def test_filtrar_recorridos(self):
        respuesta = self.client.get(reverse("mapa") + f"?recorridos={self.azul.pk}")
        mapas = respuesta.context["mapa"]["mapas"]
        self.assertEqual([m["recorrido"] for m in mapas], [self.azul])

    def test_comprar_boleto_y_ver_bus(self):
        cliente = User.objects.create_user(username="cliente", password="clave-segura-123")
        self.client.force_login(cliente)
        asientos_elegidos = [
            asiento for asiento in ASIENTOS_DISPONIBLES
            if asiento not in self.rojo.asientos_reservados
        ][:2]
        respuesta = self.client.post(reverse("compra_create", args=[self.rojo.pk]), {
            "viaje": self.viaje.pk,
            "nombre_cliente": "Cliente",
            "email": "cliente@example.com",
            "cantidad_pasajeros": 2,
            "asientos": asientos_elegidos,
        })
        compra = Compra.objects.get()
        self.assertEqual(compra.usuario, cliente)
        self.assertEqual(compra.asientos, asientos_elegidos)
        self.assertRedirects(respuesta, reverse("boleto_detail", args=[compra.codigo]))

        self.viaje.iniciar()
        datos = self.client.get(reverse("boleto_ubicacion", args=[compra.codigo])).json()
        self.assertEqual(datos["bus"]["parada_actual"], 0)
        self.assertEqual(datos["bus"]["parada_nombre"], "Centro")

        # El chofer informa que llegó a la siguiente parada
        self.viaje.avanzar_parada()
        datos = self.client.get(reverse("boleto_ubicacion", args=[compra.codigo])).json()
        self.assertEqual(datos["bus"]["parada_actual"], 1)
        self.assertIn("Puerto", datos["bus"]["texto"])

        # En la última parada ya no se puede avanzar
        with self.assertRaises(ValidationError):
            self.viaje.avanzar_parada()

        buses = self.client.get(reverse("mapa_buses")).json()["buses"]
        self.assertEqual([b["parada_nombre"] for b in buses], ["Puerto"])

        pdf = self.client.get(reverse("boleto_pdf", args=[compra.codigo]))
        self.assertContains(pdf, "window.print")
        self.assertContains(pdf, ", ".join(asientos_elegidos))
        self.assertNotContains(pdf, "addEventListener('load'")
        boleto = self.client.get(reverse("boleto_detail", args=[compra.codigo]))
        self.assertContains(boleto, "data-cerrar-detalle-al-abrir-pdf")

    def test_asientos_reservados_y_vendidos_no_se_pueden_comprar(self):
        cliente = User.objects.create_user(username="cliente", password="clave-segura-123")
        self.client.force_login(cliente)
        asientos_reservados = set(self.rojo.asientos_reservados)
        asiento_vendido = next(
            asiento for asiento in ASIENTOS_DISPONIBLES
            if asiento not in asientos_reservados
        )
        compra_existente = Compra.objects.create(
            viaje=self.viaje,
            nombre_cliente="Otro cliente",
            email="otro@example.com",
            asientos=[asiento_vendido],
        )

        respuesta = self.client.get(reverse("compra_create", args=[self.rojo.pk]))

        ocupados = respuesta.context["ocupados_por_viaje"][str(self.viaje.pk)]
        self.assertEqual(len(asientos_reservados), 4)
        self.assertTrue(asientos_reservados.issubset(ocupados))
        self.assertIn(asiento_vendido, ocupados)
        self.assertContains(respuesta, "A15")

        for asiento in (*asientos_reservados, asiento_vendido):
            with self.subTest(asiento=asiento):
                respuesta = self.client.post(
                    reverse("compra_create", args=[self.rojo.pk]),
                    {
                        "viaje": self.viaje.pk,
                        "nombre_cliente": "Cliente",
                        "email": "cliente@example.com",
                        "cantidad_pasajeros": 1,
                        "asientos": [asiento],
                    },
                )
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(Compra.objects.count(), 1)

    def test_la_cantidad_de_asientos_debe_coincidir_con_los_pasajeros(self):
        self.client.force_login(
            User.objects.create_user(username="cliente", password="clave-segura-123")
        )

        respuesta = self.client.post(reverse("compra_create", args=[self.rojo.pk]), {
            "viaje": self.viaje.pk,
            "nombre_cliente": "Cliente",
            "email": "cliente@example.com",
            "cantidad_pasajeros": 2,
            "asientos": ["A2"],
        })

        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Compra.objects.exists())
        self.assertContains(respuesta, "Elegí exactamente 2 asiento(s)")

    def test_no_se_compran_viajes_de_otro_recorrido(self):
        self.client.force_login(
            User.objects.create_user(username="cliente", password="clave-segura-123")
        )
        self.client.post(reverse("compra_create", args=[self.azul.pk]), {
            "viaje": self.viaje.pk, "nombre_cliente": "X",
            "email": "x@example.com", "cantidad_pasajeros": 1,
        })
        self.assertFalse(Compra.objects.exists())

    def test_comprar_requiere_iniciar_sesion(self):
        respuesta = self.client.get(reverse("compra_create", args=[self.rojo.pk]))

        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("cliente_login"), respuesta["Location"])
        self.assertFalse(Compra.objects.exists())

    def test_pantallas_publicas_de_acceso_renderizan(self):
        ingreso = self.client.get(reverse("cliente_login"))
        registro = self.client.get(reverse("cliente_registro"))

        self.assertContains(ingreso, "Ingresá para ver tus boletos")
        self.assertContains(ingreso, "Iniciar sesión")
        self.assertContains(ingreso, "bt-nav-account")
        self.assertContains(registro, "Creá tu cuenta")
        self.assertNotContains(registro, "150 characters or fewer")
        self.assertNotContains(registro, "too similar to your other personal information")

        cliente = User.objects.create_user(username="cliente", password="clave-segura-123")
        self.client.force_login(cliente)
        sesion = self.client.get(reverse("mis_boletos"))
        self.assertContains(sesion, "Sesión iniciada")
        self.assertNotContains(sesion, "Salir")
        self.assertContains(sesion, "Cerrar sesión")
        respuesta = self.client.post(reverse("cliente_logout"))
        self.assertRedirects(respuesta, reverse("home"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_mis_boletos_solo_muestra_las_compras_del_usuario(self):
        cliente = User.objects.create_user(username="cliente", password="clave-segura-123")
        otro_cliente = User.objects.create_user(username="otra", password="clave-segura-123")
        propia = Compra.objects.create(
            usuario=cliente, viaje=self.viaje, nombre_cliente="Cliente",
            email="cliente@example.com",
        )
        ajena = Compra.objects.create(
            usuario=otro_cliente, viaje=self.viaje, nombre_cliente="Otra",
            email="otra@example.com",
        )
        self.client.force_login(cliente)

        respuesta = self.client.get(reverse("mis_boletos"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, propia.codigo)
        self.assertNotContains(respuesta, ajena.codigo)

    def test_registro_inicia_sesion_y_redirige_a_mis_boletos(self):
        respuesta = self.client.post(reverse("cliente_registro"), {
            "username": "nueva",
            "first_name": "Nueva",
            "last_name": "Cliente",
            "email": "nueva@example.com",
            "password1": "un paseo largo",
            "password2": "un paseo largo",
        })

        self.assertRedirects(respuesta, reverse("mis_boletos"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_registro_no_redirige_a_un_host_externo(self):
        respuesta = self.client.post(reverse("cliente_registro"), {
            "username": "nueva",
            "first_name": "Nueva",
            "last_name": "Cliente",
            "email": "nueva@example.com",
            "password1": "T4co#ViajeReservado",
            "password2": "T4co#ViajeReservado",
            "next": "https://example.com/",
        })

        self.assertRedirects(respuesta, reverse("mis_boletos"))

    def test_parada_publica_muestra_sus_recorridos(self):
        centro = Parada.objects.get(nombre="Centro")

        detalle = self.client.get(reverse("parada_detail", args=[centro.pk]))
        listado = self.client.get(reverse("paradas_list"))

        self.assertContains(detalle, "Recorrido Rojo", count=1)
        self.assertContains(detalle, reverse("recorrido_detail", args=[self.rojo.pk]))
        tarjetas = listado.content.decode().split('<article class="bt-place-card h-100">')[1:]
        self.assertEqual(
            sum("Recorrido Rojo" in tarjeta for tarjeta in tarjetas),
            2,
        )
        self.assertTrue(all(tarjeta.count("Recorrido Rojo") <= 1 for tarjeta in tarjetas))

    def test_cargar_varias_imagenes(self):
        import base64, shutil, tempfile
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from django.utils.datastructures import MultiValueDict
        from .forms import ParadaForm

        gif = base64.b64decode("R0lGODlhAQABAIAAAP///wAAACH5BAEAAAAALAAAAAABAAEAAAICRAEAOw==")
        carpeta = tempfile.mkdtemp()
        try:
            with override_settings(MEDIA_ROOT=carpeta):
                parada = Parada.objects.get(nombre="Centro")
                form = ParadaForm(
                    data={"nombre": "Centro", "direccion": "Calle 1", "descripcion": ""},
                    files=MultiValueDict({"imagenes": [
                        SimpleUploadedFile("a.gif", gif, "image/gif"),
                        SimpleUploadedFile("b.gif", gif, "image/gif"),
                    ]}),
                    instance=parada,
                )
                self.assertTrue(form.is_valid(), form.errors)
                form.save()
                self.assertEqual(parada.imagenes.count(), 2)
        finally:
            shutil.rmtree(carpeta, ignore_errors=True)


class AvanzarParadaVistaTests(TestCase):
    """El chofer avanza de parada desde el panel."""

    def setUp(self):
        self.recorrido = Recorrido.objects.create(
            color="Verde", hora_inicio="08:00", hora_fin="18:00", duracion_aproximada=60,
        )
        for orden, nombre in enumerate(["A", "B"], start=1):
            parada = Parada.objects.create(nombre=nombre, direccion="X")
            RecorridoParada.objects.create(recorrido=self.recorrido, parada=parada, orden=orden)

        self.usuario = User.objects.create_user("chofer1", password="clave-segura-123")
        self.usuario.groups.add(Group.objects.get_or_create(name="Chofer")[0])
        chofer = Chofer.objects.create(nombre="C", apellido="D", usuario=self.usuario)
        bus = Autobus.objects.create(patente="ZZ9", numero_unidad=3, fecha_compra=timezone.localdate())
        self.viaje = Viaje.objects.create(
            bus=bus, chofer=chofer, recorrido=self.recorrido,
            fecha_hora_inicio_programada=timezone.now(),
        )
        self.viaje.iniciar()

    def test_chofer_avanza_parada(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.post(reverse("viaje_avanzar_parada", args=[self.viaje.pk]))
        self.assertRedirects(respuesta, reverse("viaje_list"))
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.parada_actual, 1)
        self.assertIsNotNone(self.viaje.llegada_parada)

    def test_anonimo_no_puede_avanzar(self):
        self.client.post(reverse("viaje_avanzar_parada", args=[self.viaje.pk]))
        self.viaje.refresh_from_db()
        self.assertEqual(self.viaje.parada_actual, 0)

    def test_detalle_del_recorrido_muestra_la_parada_del_bus(self):
        self.client.force_login(self.usuario)
        self.client.post(reverse("viaje_avanzar_parada", args=[self.viaje.pk]))
        self.client.logout()

        respuesta = self.client.get(reverse("recorrido_detail", args=[self.recorrido.pk]))
        self.assertEqual(respuesta.context["paradas_con_bus"], {1})
        self.assertContains(respuesta, "Está en la parada 2: B")
        self.assertContains(respuesta, "El bus está en esta parada")

        datos = self.client.get(reverse("mapa_buses") + f"?recorrido={self.recorrido.pk}").json()
        self.assertEqual([b["parada_actual"] for b in datos["buses"]], [1])
