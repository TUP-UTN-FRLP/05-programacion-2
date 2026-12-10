// Listas desplegables con el estilo del portal.
// La lista nativa de un <select> no se puede decorar con CSS, así que cada select con la clase
// "form-select" se reemplaza visualmente por un botón y una lista propia. El <select> original
// queda oculto dentro del formulario y se actualiza solo, así el envío funciona igual que antes.
(function () {
    let contador = 0;

    function cerrarTodas(excepto) {
        document.querySelectorAll(".selector.abierto").forEach(function (s) {
            if (s !== excepto) cerrar(s);
        });
    }

    function cerrar(selector) {
        selector.classList.remove("abierto", "hacia-arriba");
        selector.querySelector(".selector-boton").setAttribute("aria-expanded", "false");
    }

    function preparar(select) {
        if (select.dataset.selector || select.multiple) return;
        select.dataset.selector = "1";
        const id = select.id || "selector" + (++contador);

        const selector = document.createElement("div");
        selector.className = "selector";
        const boton = document.createElement("button");
        boton.type = "button";
        boton.id = id + "_selector";
        boton.className = "form-select selector-boton text-start" + (select.classList.contains("is-invalid") ? " is-invalid" : "");
        boton.setAttribute("aria-haspopup", "listbox");
        boton.setAttribute("aria-expanded", "false");
        const lista = document.createElement("ul");
        lista.className = "selector-lista";
        lista.setAttribute("role", "listbox");
        lista.id = id + "_lista";
        boton.setAttribute("aria-controls", lista.id);

        Array.from(select.options).forEach(function (opcion, i) {
            const item = document.createElement("li");
            item.className = "selector-opcion" + (opcion.value === "" ? " vacia" : "");
            item.setAttribute("role", "option");
            item.tabIndex = -1;
            item.dataset.indice = i;
            item.textContent = opcion.textContent;
            lista.appendChild(item);
        });

        function actualizar() {
            const elegida = select.options[select.selectedIndex];
            boton.textContent = elegida ? elegida.textContent : "";
            boton.classList.toggle("vacio", !elegida || elegida.value === "");
            lista.querySelectorAll(".selector-opcion").forEach(function (item) {
                const si = Number(item.dataset.indice) === select.selectedIndex;
                item.classList.toggle("elegida", si);
                item.setAttribute("aria-selected", si ? "true" : "false");
            });
        }

        function abrir() {
            cerrarTodas(selector);
            selector.classList.add("abierto");
            boton.setAttribute("aria-expanded", "true");
            // La lista se posiciona sobre la ventana (position: fixed) para poder salir
            // por encima del borde del modal en lugar de quedar cortada adentro.
            // Si la página tiene zoom por CSS, las medidas se pasan a la escala de la página.
            const z = parseFloat(getComputedStyle(document.documentElement).zoom) || 1;
            const r = boton.getBoundingClientRect();
            const caja = { left: r.left / z, top: r.top / z, bottom: r.bottom / z, width: r.width / z };
            const altoVentana = window.innerHeight / z;
            const margen = 8;
            const abajo = altoVentana - caja.bottom - margen * 2;
            const arriba = caja.top - margen * 2;
            lista.style.maxHeight = "";
            const alto = Math.min(lista.scrollHeight, 280);
            const haciaArriba = abajo < alto && arriba > abajo;
            lista.style.left = caja.left + "px";
            lista.style.width = caja.width + "px";
            lista.style.maxHeight = Math.min(280, haciaArriba ? arriba : abajo) + "px";
            if (haciaArriba) {
                lista.style.top = "auto";
                lista.style.bottom = (altoVentana - caja.top + margen) + "px";
            } else {
                lista.style.bottom = "auto";
                lista.style.top = (caja.bottom + margen) + "px";
            }
            selector.classList.toggle("hacia-arriba", haciaArriba);
            (lista.querySelector(".elegida") || lista.querySelector(".selector-opcion")).focus({ preventScroll: true });
        }

        function elegir(item) {
            select.selectedIndex = Number(item.dataset.indice);
            select.dispatchEvent(new Event("change", { bubbles: true }));
            actualizar();
            cerrar(selector);
            boton.focus();
        }

        boton.addEventListener("click", function () {
            selector.classList.contains("abierto") ? cerrar(selector) : abrir();
        });
        boton.addEventListener("keydown", function (e) {
            if (["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); abrir(); }
        });
        lista.addEventListener("click", function (e) {
            const item = e.target.closest(".selector-opcion");
            if (item) elegir(item);
        });
        lista.addEventListener("keydown", function (e) {
            const items = Array.from(lista.querySelectorAll(".selector-opcion"));
            const actual = items.indexOf(document.activeElement);
            if (e.key === "ArrowDown") { e.preventDefault(); (items[actual + 1] || items[actual]).focus(); }
            else if (e.key === "ArrowUp") { e.preventDefault(); (items[actual - 1] || items[actual]).focus(); }
            else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); if (items[actual]) elegir(items[actual]); }
            else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); cerrar(selector); boton.focus(); }
            else if (e.key === "Tab") { cerrar(selector); }
            else if (e.key.length === 1) {
                // Saltar a la primera opción que empieza con la letra tocada.
                const letra = e.key.toLowerCase();
                const encontrada = items.find(function (it) { return it.textContent.trim().toLowerCase().startsWith(letra); });
                if (encontrada) encontrada.focus();
            }
        });
        select.addEventListener("change", actualizar);

        // El label apunta ahora al botón.
        document.querySelectorAll('label[for="' + select.id + '"]').forEach(function (label) { label.htmlFor = boton.id; });

        select.classList.add("visually-hidden");
        select.tabIndex = -1;
        select.setAttribute("aria-hidden", "true");
        select.after(selector);
        selector.append(boton, lista);
        actualizar();
    }

    window.prepararSelects = function (raiz) {
        (raiz || document).querySelectorAll("select.form-select").forEach(preparar);
    };

    document.addEventListener("click", function (e) {
        if (!e.target.closest(".selector")) cerrarTodas(null);
    });
    // Como la lista queda fija sobre la ventana, se cierra si se mueve la página o el modal.
    document.addEventListener("scroll", function (e) {
        if (!(e.target.closest && e.target.closest(".selector-lista"))) cerrarTodas(null);
    }, true);
    window.addEventListener("resize", function () { cerrarTodas(null); });
    document.addEventListener("DOMContentLoaded", function () { window.prepararSelects(document); });
})();
