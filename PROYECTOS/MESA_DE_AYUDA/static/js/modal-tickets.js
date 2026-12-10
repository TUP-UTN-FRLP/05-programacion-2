// Abre los tickets y el formulario de "Nuevo ticket" en un modal, sin salir de la página.
// - Los links con el atributo data-modal se cargan adentro del modal.
// - Los formularios del modal (abrir, comentar, asignar, resolver) se envían sin recargar
//   y el modal muestra la respuesta (el ticket actualizado o el formulario con errores).
// - Al cerrar el modal, si algo cambió, se recarga la página para actualizar listados y contadores.
// Si algo falla (o el navegador no tiene JavaScript), los links funcionan como páginas normales.
(function () {
    const elemento = document.getElementById("modalTicket");
    if (!elemento || !window.bootstrap) return;

    const contenido = document.getElementById("modalTicketContenido");
    const modal = bootstrap.Modal.getOrCreateInstance(elemento);
    const CARGANDO = '<div class="modal-body text-center py-5"><div class="spinner-border text-info" role="status"><span class="visually-hidden">Cargando...</span></div></div>';
    let huboCambios = false;

    async function cargar(url, opciones = {}) {
        try {
            const respuesta = await fetch(url, { ...opciones, headers: { "X-Modal": "1" }, credentials: "same-origin" });
            const html = await respuesta.text();
            // Si la respuesta no es para el modal (por ejemplo, la sesión venció), se navega normalmente.
            if (!respuesta.ok || !html.includes("data-modal-contenido")) {
                window.location.href = respuesta.url;
                return;
            }
            contenido.innerHTML = html;
            const primerCampo = contenido.querySelector("[autofocus], .modal-body input, .modal-body select, .modal-body textarea");
            if (primerCampo && opciones.method !== "POST") primerCampo.focus();
            else elemento.focus();  // el botón que se apretó ya no existe: así Escape sigue cerrando el modal
        } catch (error) {
            window.location.href = url;
        }
    }

    document.addEventListener("click", function (evento) {
        const link = evento.target.closest("a[data-modal]");
        // Ctrl/Cmd/Shift + clic sigue abriendo en otra pestaña.
        if (!link || evento.ctrlKey || evento.metaKey || evento.shiftKey || evento.button !== 0) return;
        evento.preventDefault();
        contenido.innerHTML = CARGANDO;
        modal.show();
        cargar(link.href);
    });

    contenido.addEventListener("submit", function (evento) {
        const formulario = evento.target;
        evento.preventDefault();
        formulario.querySelectorAll("button[type=submit]").forEach(function (boton) {
            boton.disabled = true;
            boton.insertAdjacentHTML("afterbegin", '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>');
        });
        huboCambios = true;
        cargar(formulario.action, { method: "POST", body: new FormData(formulario) }).then(function () {
            contenido.closest(".modal-dialog").querySelector(".modal-body")?.scrollTo({ top: 0, behavior: "smooth" });
        });
    });

    elemento.addEventListener("hidden.bs.modal", function () {
        contenido.innerHTML = "";
        if (huboCambios) window.location.reload();
    });
})();
