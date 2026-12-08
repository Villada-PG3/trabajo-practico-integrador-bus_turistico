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
from django.utils import timezone
from django.utils.text import Truncator

from .models import Recorrido, RecorridoParada, Viaje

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


# ---------------------------------------------------------------
# Posicion del bus
# ---------------------------------------------------------------
def posicion_bus(viaje, paradas):
    """
    Indica en que parada esta el bus de un viaje.

    `paradas` son los RecorridoParada del recorrido ordenados. La posicion
    la informa el chofer desde el panel cada vez que llega a una parada
    (Viaje.parada_actual). Devuelve None si el viaje no esta programado
    ni en curso.
    """
    cantidad = len(paradas)
    if not cantidad or viaje.estado not in ("PROGRAMADO", "EN_CURSO"):
        return None

    indice = 0 if viaje.estado == "PROGRAMADO" else min(viaje.parada_actual or 0, cantidad - 1)
    parada = paradas[indice].parada

    if viaje.estado == "PROGRAMADO":
        texto = (
            f"Esperando en la parada 1 ({parada.nombre}). Sale el "
            f"{timezone.localtime(viaje.fecha_hora_inicio_programada):%d/%m a las %H:%M} hs."
        )
    else:
        texto = f"Está en la parada {indice + 1}: {parada.nombre}"
        if viaje.llegada_parada:
            texto += f" (llegó a las {timezone.localtime(viaje.llegada_parada):%H:%M} hs)"
        texto += "."
        if indice + 1 < cantidad:
            texto += f" Próxima parada: {paradas[indice + 1].parada.nombre}."
        else:
            texto += " Es la última parada del recorrido."

    x, y = punto_en_circuito(indice * LARGO_CIRCUITO / cantidad)

    return {
        "id_viaje": viaje.pk,
        "unidad": viaje.bus.numero_unidad,
        "estado": viaje.get_estado_display(),
        "x": round(x, 1),
        "y": round(y, 1),
        "parada_actual": indice,
        "parada_nombre": parada.nombre,
        "texto": texto,
    }


def buses_del_recorrido(recorrido, paradas):
    """Posiciones de los buses en curso del recorrido."""
    viajes = (
        Viaje.objects.filter(recorrido=recorrido, estado="EN_CURSO")
        .select_related("bus", "recorrido")
    )
    return [p for p in (posicion_bus(v, paradas) for v in viajes) if p]


# ---------------------------------------------------------------
# Recomendacion de recorridos segun los atractivos elegidos
# ---------------------------------------------------------------
def recomendar_recorridos(atractivos):
    """
    Ordena los recorridos segun cuantos de los atractivos elegidos se
    pueden visitar bajando en alguna de sus paradas. Ante empate, gana el
    recorrido mas corto. Solo devuelve recorridos con al menos un atractivo.
    """
    elegidos = {a.pk for a in atractivos}
    if not elegidos:
        return []

    resultado = []
    recorridos = Recorrido.objects.prefetch_related(
        "paradas_asociadas__parada__atractivos"
    )
    for recorrido in recorridos:
        cubiertos, paradas = set(), []
        for rp in recorrido.paradas_asociadas.all():
            cerca = [a for a in rp.parada.atractivos.all() if a.pk in elegidos]
            if cerca:
                cubiertos.update(a.pk for a in cerca)
                paradas.append({"orden": rp.orden, "parada": rp.parada, "atractivos": cerca})
        if cubiertos:
            resultado.append({
                "recorrido": recorrido,
                "cubiertos": len(cubiertos),
                "faltantes": [a for a in atractivos if a.pk not in cubiertos],
                "paradas": sorted(paradas, key=lambda p: p["orden"]),
                "completo": cubiertos == elegidos,
            })

    resultado.sort(key=lambda r: (-r["cubiertos"], r["recorrido"].duracion_aproximada))
    return resultado


# ---------------------------------------------------------------
# Mapa general: varios recorridos, sus paradas y sus buses
# ---------------------------------------------------------------
def construir_mapa_general(recorridos, atractivos_elegidos=()):
    """
    Arma un mapa compacto por cada recorrido, con sus paradas, los buses
    que estan circulando y las paradas destacadas por tener alguno de los
    atractivos que eligio el cliente.
    """
    elegidos = {a.pk for a in atractivos_elegidos}
    mapas = []
    for recorrido in recorridos:
        asociadas = list(recorrido.paradas_asociadas.all())
        cantidad = len(asociadas)
        puntos = []
        for indice, rp in enumerate(asociadas):
            x, y = punto_en_circuito(indice * LARGO_CIRCUITO / cantidad)
            lx, ly, ancla = _posicion_etiqueta(x, y)
            destacada = any(a.pk in elegidos for a in rp.parada.atractivos.all())
            puntos.append({
                "numero": f"{indice + 1:02d}",
                "nombre": rp.parada.nombre,
                "etiqueta": Truncator(rp.parada.nombre).chars(22),
                "url": reverse("parada_detail", args=[rp.parada.pk]),
                "destacada": destacada,
                "x": round(x, 1), "y": round(y, 1),
                "lx": round(lx, 1), "ly": round(ly, 1),
                "ancla": ancla,
            })
        mapas.append({
            "recorrido": recorrido,
            "puntos": puntos,
            "buses": buses_del_recorrido(recorrido, asociadas),
        })

    return {"ancho": ANCHO, "alto": ALTO, "trazado": TRAZADO, "mapas": mapas}