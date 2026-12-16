// Tooltips de Bootstrap para todo el portal.
// Cualquier elemento con atributo "title" muestra el tooltip de Bootstrap en lugar del nativo del navegador.
// Se crean recién cuando el mouse (o el foco) llega al elemento, así también funcionan
// con el contenido que se carga después dentro del modal.
(function () {
    const SELECTOR = "[title]:not(title):not(svg [title]), [data-bs-title]";

    function tooltipDe(elemento) {
        return bootstrap.Tooltip.getOrCreateInstance(elemento, {
            container: "body",
            // En el menú se abren hacia abajo, para no quedar contra el borde de la portada.
            placement: elemento.closest(".menu-pildora") ? "bottom" : "top",
            trigger: "hover focus",
            delay: { show: 150, hide: 0 },
        });
    }

    // Los campos obligatorios muestran al pasar el mouse el aviso nativo del navegador ("Rellena este campo.").
    // Un title vacío lo apaga; el aviso de validación al enviar el formulario se sigue mostrando igual.
    function apagarAvisoNativo(evento) {
        const campo = evento.target;
        if (campo.matches && campo.matches("input[required], textarea[required], select[required]") && !campo.hasAttribute("title")) {
            campo.setAttribute("title", "");
        }
    }
    document.addEventListener("mouseover", apagarAvisoNativo, true);

    function alEntrar(evento) {
        const elemento = evento.target.closest && evento.target.closest(SELECTOR);
        if (!elemento || bootstrap.Tooltip.getInstance(elemento)) return;
        if (!elemento.getAttribute("title") && !elemento.getAttribute("data-bs-title")) return;
        tooltipDe(elemento).show();
    }
    document.addEventListener("mouseover", alEntrar);
    document.addEventListener("focusin", alEntrar);

    // Al hacer clic se esconde (por ejemplo, un botón que abre el modal no deja el tooltip colgado).
    document.addEventListener("click", function (evento) {
        const elemento = evento.target.closest && evento.target.closest("[data-bs-original-title]");
        const tooltip = elemento && bootstrap.Tooltip.getInstance(elemento);
        if (tooltip) tooltip.hide();
    });

    // Si un elemento con tooltip desaparece de la página (se recarga el modal), se descarta su tooltip.
    new MutationObserver(function (cambios) {
        cambios.forEach(function (cambio) {
            cambio.removedNodes.forEach(function (nodo) {
                if (nodo.nodeType !== 1) return;
                [nodo, ...nodo.querySelectorAll("[data-bs-original-title]")].forEach(function (el) {
                    const tooltip = bootstrap.Tooltip.getInstance(el);
                    if (tooltip) tooltip.dispose();
                });
            });
        });
    }).observe(document.body, { childList: true, subtree: true });
})();
