/*
 * Mapa interactivo del recorrido.
 * Al elegir una parada se muestra su informacion en el panel de abajo.
 * Los datos llegan desde Django con json_script (elemento #datos-mapa).
 */
(function () {
    'use strict';

    var datos = document.getElementById('datos-mapa');
    var panel = document.getElementById('mapa-detalle');

    if (!datos || !panel) {
        return;
    }

    var paradas = JSON.parse(datos.textContent);
    var puntos = Array.prototype.slice.call(
        document.querySelectorAll('.bt-mapa-parada')
    );
    var enlacePdf = document.querySelector('[data-cerrar-detalle-al-abrir-pdf]');
    var actual = -1;

    if (enlacePdf) {
        enlacePdf.addEventListener('click', function () {
            panel.hidden = true;
        });
    }

    // Se arma todo con textContent (nunca con innerHTML),
    // asi los textos cargados en la base no pueden inyectar HTML.
    function crear(etiqueta, clase, texto) {
        var elemento = document.createElement(etiqueta);
        if (clase) {
            elemento.className = clase;
        }
        if (texto !== undefined) {
            elemento.textContent = texto;
        }
        return elemento;
    }

    function boton(texto, destino) {
        var b = crear('button', 'bt-mapa-boton', texto);
        b.type = 'button';
        b.addEventListener('click', function () {
            mostrar((actual + destino + paradas.length) % paradas.length, true);
        });
        return b;
    }

    function mostrar(indice, desplazar) {
        var p = paradas[indice];
        if (!p) {
            return;
        }
        actual = indice;
        panel.hidden = false;

        puntos.forEach(function (punto) {
            punto.classList.toggle('activa', Number(punto.dataset.indice) === indice);
        });

        panel.replaceChildren();

        var ficha = crear('div', 'bt-mapa-ficha' + (p.imagen ? '' : ' sin-foto'));

        if (p.imagen) {
            var foto = crear('img', 'bt-mapa-foto');
            foto.src = p.imagen;
            foto.alt = 'Foto de ' + p.nombre;
            ficha.appendChild(foto);
        }

        var cuerpo = crear('div', 'bt-mapa-cuerpo');
        cuerpo.appendChild(crear('span', 'bt-card-small-label', 'PARADA ' + p.numero));
        cuerpo.appendChild(crear('h3', 'bt-mapa-nombre', p.nombre));
        cuerpo.appendChild(crear('p', 'bt-mapa-direccion', p.direccion));

        if (p.conexion) {
            cuerpo.appendChild(crear(
                'span', 'bt-mapa-conexion',
                'Conexión con: ' + p.otros_recorridos.join(', ')
            ));
        }

        if (p.descripcion) {
            cuerpo.appendChild(crear('p', 'bt-mapa-descripcion', p.descripcion));
        }

        cuerpo.appendChild(crear('h4', 'bt-mapa-subtitulo', 'Atractivos cercanos'));

        if (p.atractivos.length) {
            var lista = crear('ul', 'bt-mapa-atractivos');
            p.atractivos.forEach(function (a) {
                var item = crear('li');
                var enlace = crear('a', '', a.nombre);
                enlace.href = a.url;
                item.appendChild(enlace);
                item.appendChild(crear('span', 'bt-mapa-estrellas', a.estrellas));
                lista.appendChild(item);
            });
            cuerpo.appendChild(lista);
        } else {
            cuerpo.appendChild(crear(
                'p', 'bt-mapa-direccion',
                'Esta parada todavía no tiene atractivos cargados.'
            ));
        }

        var acciones = crear('div', 'bt-mapa-acciones');
        acciones.appendChild(boton('← Parada anterior', -1));
        acciones.appendChild(boton('Parada siguiente →', 1));

        var ver = crear('a', 'bt-catalog-link', 'Ver parada completa ↗');
        ver.href = p.url;
        acciones.appendChild(ver);

        cuerpo.appendChild(acciones);
        ficha.appendChild(cuerpo);
        panel.appendChild(ficha);

        if (desplazar) {
            panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
    }

    puntos.forEach(function (punto) {
        var indice = Number(punto.dataset.indice);

        punto.addEventListener('click', function () {
            mostrar(indice, true);
        });

        punto.addEventListener('keydown', function (evento) {
            if (evento.key === 'Enter' || evento.key === ' ') {
                evento.preventDefault();
                mostrar(indice, true);
            }
        });
    });
})();