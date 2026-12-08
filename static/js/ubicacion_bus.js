/*
 * Mapa en vivo: cada 10 segundos consulta en que parada esta cada bus
 * y mueve su marcador en el mapa.
 *
 * - En el boleto (#bus-estado) consulta BoletoUbicacionView: un solo bus.
 * - En el mapa general y en el detalle del recorrido (#mapa-en-vivo) consulta
 *   MapaBusesView. Si algun bus cambio de parada, se recarga la pagina para
 *   mostrar los textos y la parada marcada actualizados.
 * La parada la informa el chofer desde el panel al llegar a cada una.
 */
(function () {
    'use strict';

    var INTERVALO = 10000;
    var boleto = document.getElementById('bus-estado');
    var general = document.getElementById('mapa-en-vivo');
    var contenedor = boleto || general;

    if (!contenedor) {
        return;
    }

    function moverMarcador(bus) {
        var marcador = document.getElementById('bus-' + bus.id_viaje);
        if (!marcador) {
            return false;
        }
        marcador.setAttribute('transform', 'translate(' + bus.x + ' ' + bus.y + ')');
        var titulo = marcador.querySelector('title');
        if (titulo) {
            titulo.textContent = 'Unidad ' + bus.unidad + ' · ' + bus.texto;
        }
        return true;
    }

    function actualizarBoleto(datos) {
        var texto = document.getElementById('bus-estado-texto');
        if (!datos.bus) {
            texto.textContent = 'El viaje ya no está en circulación.';
            return;
        }
        texto.textContent = datos.bus.texto;
        moverMarcador(datos.bus);
        marcarParada(datos.bus.parada_actual);
    }

    // Resalta en el mapa la parada donde esta el bus
    function marcarParada(indice) {
        document.querySelectorAll('.bt-mapa-parada').forEach(function (parada) {
            parada.classList.toggle('con-bus', Number(parada.dataset.indice) === indice);
        });
    }

    function actualizarGeneral(datos) {
        var marcadores = document.querySelectorAll('.bt-mapa-bus');
        var cambio = false;

        marcadores.forEach(function (marcador) {
            var id = Number(marcador.id.replace('bus-', ''));
            var bus = datos.buses.filter(function (b) { return b.id_viaje === id; })[0];
            // El bus termino su viaje o llego a otra parada
            if (!bus || String(bus.parada_actual) !== marcador.dataset.parada) {
                cambio = true;
            }
        });

        // Salio un bus nuevo en un recorrido que se esta mostrando
        datos.buses.forEach(function (bus) {
            if (!document.getElementById('bus-' + bus.id_viaje) && contenedor.dataset.url.indexOf('recorrido=') !== -1) {
                cambio = true;
            }
        });

        if (cambio) {
            window.location.reload();
        }
    }

    function actualizar() {
        fetch(contenedor.dataset.url, { headers: { 'Accept': 'application/json' } })
            .then(function (respuesta) { return respuesta.json(); })
            .then(boleto ? actualizarBoleto : actualizarGeneral)
            .catch(function () { /* si falla, se reintenta en la proxima vuelta */ });
    }

    setInterval(actualizar, INTERVALO);
})();
