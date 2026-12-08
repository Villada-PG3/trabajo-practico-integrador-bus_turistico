/*
 * Actualiza cada 20 segundos la posicion del bus en el mapa del boleto.
 * Consulta la vista BoletoUbicacionView (devuelve JSON).
 */
(function () {
    'use strict';

    var estado = document.getElementById('bus-estado');
    var texto = document.getElementById('bus-estado-texto');
    if (!estado || !texto) {
        return;
    }

    function actualizar() {
        fetch(estado.dataset.url, { headers: { 'Accept': 'application/json' } })
            .then(function (respuesta) { return respuesta.json(); })
            .then(function (datos) {
                var bus = datos.bus;
                if (!bus) {
                    texto.textContent = 'El viaje ya no está en circulación.';
                    return;
                }
                var mensaje = bus.texto;
                if (bus.parada_actual !== null) {
                    mensaje += ' Cerca de la parada ' + (bus.parada_actual + 1) + '.';
                }
                texto.textContent = mensaje;

                var marcador = document.getElementById('bus-' + bus.id_viaje);
                if (marcador) {
                    marcador.setAttribute('transform', 'translate(' + bus.x + ' ' + bus.y + ')');
                }
            })
            .catch(function () { /* si falla, se reintenta en la proxima vuelta */ });
    }

    setInterval(actualizar, 20000);
})();
