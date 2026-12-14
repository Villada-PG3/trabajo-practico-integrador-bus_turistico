(() => {
    const viaje = document.getElementById("id_viaje");
    const cantidad = document.getElementById("id_cantidad_pasajeros");
    const mapa = document.getElementById("bt-seat-map");
    const estado = document.getElementById("bt-seat-status");
    const datosOcupacion = document.getElementById("bt-seat-occupancy");

    if (!viaje || !cantidad || !mapa || !estado || !datosOcupacion) {
        return;
    }

    const ocupadosPorViaje = JSON.parse(datosOcupacion.textContent);
    const asientos = Array.from(mapa.querySelectorAll(".bt-seat-checkbox"));

    function actualizarAsientos() {
        const ocupados = new Set(ocupadosPorViaje[viaje.value] || []);
        const seleccionados = asientos.filter((asiento) => asiento.checked);
        const limite = Number.parseInt(cantidad.value, 10) || 0;

        asientos.forEach((asiento) => {
            const ocupado = ocupados.has(asiento.value);
            const etiqueta = asiento.closest(".bt-seat");
            asiento.disabled = !viaje.value || ocupado
                || (!asiento.checked && seleccionados.length >= limite);
            etiqueta.classList.toggle("is-occupied", ocupado);
            etiqueta.classList.toggle("is-selected", asiento.checked);
        });

        estado.textContent = `Elegidos: ${seleccionados.length} de ${limite}. `
            + `${ocupados.size} asientos ocupados en esta salida.`;
    }

    viaje.addEventListener("change", () => {
        asientos.forEach((asiento) => {
            asiento.checked = false;
        });
        actualizarAsientos();
    });
    cantidad.addEventListener("input", actualizarAsientos);
    asientos.forEach((asiento) => {
        asiento.addEventListener("change", actualizarAsientos);
    });

    actualizarAsientos();
})();
