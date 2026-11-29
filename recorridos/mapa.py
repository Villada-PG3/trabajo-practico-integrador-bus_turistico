"""
Mapa esquematico de un recorrido.

El circuito se dibuja como una pista con dos tramos rectos (arriba y abajo)
unidos por dos curvas, igual que en los mapas de lineas de transporte.
Las paradas se reparten a distancias iguales a lo largo de esa pista,
empezando por el centro del tramo superior y avanzando hacia la izquierda.

Todas las coordenadas son del SVG (viewBox de ANCHO x ALTO).
"""
import math

from django.urls import reverse
from django.utils.text import Truncator

from .models import RecorridoParada

# ---------------------------------------------------------------
# Geometria del circuito
# ---------------------------------------------------------------
ANCHO, ALTO = 1000, 510
X_IZQUIERDA, X_CENTRO, X_DERECHA = 230, 500, 770
Y_ARRIBA, Y_ABAJO = 210, 300

RADIO = (Y_ABAJO - Y_ARRIBA) / 2
Y_MEDIO = (Y_ARRIBA + Y_ABAJO) / 2

TRAMO_SUPERIOR = X_CENTRO - X_IZQUIERDA
TRAMO_INFERIOR = X_DERECHA - X_IZQUIERDA
SEMICIRCULO = math.pi * RADIO
LARGO_CIRCUITO = 2 * TRAMO_SUPERIOR + TRAMO_INFERIOR + 2 * SEMICIRCULO

# Linea del circuito: sentido antihorario, arrancando en el centro de arriba
TRAZADO = (
    f"M{X_CENTRO},{Y_ARRIBA} H{X_IZQUIERDA} "
    f"A{RADIO:g},{RADIO:g} 0 0 0 {X_IZQUIERDA},{Y_ABAJO} "
    f"H{X_DERECHA} "
    f"A{RADIO:g},{RADIO:g} 0 0 0 {X_DERECHA},{Y_ARRIBA} "
    f"H{X_CENTRO} Z"
)


def punto_en_circuito(distancia):
    """Devuelve (x, y) del punto que esta a `distancia` del inicio del circuito."""
    d = distancia % LARGO_CIRCUITO

    # 1) Tramo superior, hacia la izquierda
    if d < TRAMO_SUPERIOR:
        return X_CENTRO - d, Y_ARRIBA
    d -= TRAMO_SUPERIOR

    # 2) Curva izquierda, de arriba hacia abajo
    if d < SEMICIRCULO:
        t = d / RADIO
        return X_IZQUIERDA - RADIO * math.sin(t), Y_MEDIO - RADIO * math.cos(t)
    d -= SEMICIRCULO

    # 3) Tramo inferior, hacia la derecha
    if d < TRAMO_INFERIOR:
        return X_IZQUIERDA + d, Y_ABAJO
    d -= TRAMO_INFERIOR

    # 4) Curva derecha, de abajo hacia arriba
    if d < SEMICIRCULO:
        t = d / RADIO
        return X_DERECHA + RADIO * math.sin(t), Y_MEDIO + RADIO * math.cos(t)
    d -= SEMICIRCULO

    # 5) Tramo superior, de vuelta hacia el centro
    return X_DERECHA - d, Y_ARRIBA


def _posicion_etiqueta(x, y):
    """
    Las etiquetas van inclinadas 45 grados. En la mitad superior del
    circuito salen hacia arriba y a la derecha; en la inferior, hacia
    abajo y a la izquierda.
    """
    if y < Y_MEDIO:
        return x - 4, y - 26, "start"
    return x + 4, y + 30, "end"


def construir_mapa(recorrido):
    """
    Arma los datos del mapa de un recorrido:
    - `puntos`: lo que necesita el template para dibujar cada parada.
    - `datos`: lo que necesita el JavaScript para mostrar el detalle.
    """
    asociadas = list(recorrido.paradas_asociadas.all())
    cantidad = len(asociadas)

    # Otros recorridos que pasan por cada parada (para marcar las conexiones)
    otros = {}
    if asociadas:
        cruces = (
            RecorridoParada.objects
            .filter(parada_id__in=[rp.parada_id for rp in asociadas])
            .exclude(recorrido=recorrido)
            .select_related("recorrido")
            .order_by("recorrido__color")
        )
        for cruce in cruces:
            otros.setdefault(cruce.parada_id, []).append(cruce.recorrido.nombre)

    puntos, datos = [], []
    for indice, rp in enumerate(asociadas):
        parada = rp.parada
        conexion = parada.pk in otros

        x, y = punto_en_circuito(indice * LARGO_CIRCUITO / cantidad)
        lx, ly, ancla = _posicion_etiqueta(x, y)

        nombre_corto = Truncator(parada.nombre).chars(22)
        etiqueta = f"{nombre_corto} (Conexión)" if conexion else nombre_corto

        puntos.append({
            "indice": indice,
            "numero": f"{indice + 1:02d}",
            "nombre": parada.nombre,
            "etiqueta": etiqueta,
            "conexion": conexion,
            "x": round(x, 1),
            "y": round(y, 1),
            "lx": round(lx, 1),
            "ly": round(ly, 1),
            "ancla": ancla,
        })

        datos.append({
            "numero": f"{indice + 1:02d}",
            "nombre": parada.nombre,
            "direccion": parada.direccion,
            "descripcion": parada.descripcion,
            "imagen": parada.imagen.url if parada.imagen else "",
            "url": reverse("parada_detail", args=[parada.pk]),
            "conexion": conexion,
            "otros_recorridos": otros.get(parada.pk, []),
            "atractivos": [
                {
                    "nombre": atractivo.nombre,
                    "estrellas": atractivo.estrellas,
                    "calificacion": atractivo.calificacion,
                    "url": reverse("atractivo_detail", args=[atractivo.pk]),
                }
                for atractivo in parada.atractivos.all()
            ],
        })

    return {
        "ancho": ANCHO,
        "alto": ALTO,
        "trazado": TRAZADO,
        "puntos": puntos,
        "datos": datos,
    }