// Abre en una ventana los enlaces con data-modal. La pagina de destino es la
// misma de siempre: aca se trae con fetch y se muestra solo su contenido.
// Sin JavaScript, los enlaces siguen funcionando como paginas comunes.
const modal = document.querySelector('#modal');
const modalContenido = modal.querySelector('.modal-contenido');
const modalMensajes = modal.querySelector('.modal-mensajes');
let pasos = [];  // Direcciones abiertas, para poder volver a la anterior

// Evita que los id de la ventana se repitan con los de la pagina
function prefijarIds(parte) {
    ['id', 'for', 'form', 'aria-describedby', 'popovertarget'].forEach((nombre) => {
        parte.querySelectorAll(`[${nombre}]`).forEach((elemento) => {
            elemento.setAttribute(nombre, `modal-${elemento.getAttribute(nombre)}`);
        });
    });
}

// Desplegables con busqueda (socio y clase en Nueva inscripcion)
function prepararBuscadores(parte) {
    parte.querySelectorAll('select[data-buscador]').forEach((select) => {
        new TomSelect(select, {
            create: false,
            placeholder: select.dataset.buscador,
            render: { no_results: () => '<div class="no-results">Sin coincidencias</div>' },
        });
    });
}

function mostrar(pagina) {
    const contenido = pagina.querySelector('main .contenido');
    if (!contenido) {
        return false;
    }
    prefijarIds(contenido);
    modal.querySelector('#modal-titulo').textContent =
        pagina.querySelector('main h1').textContent.trim();
    modalContenido.replaceChildren(...contenido.childNodes);
    prepararBuscadores(modalContenido);
    modalContenido.querySelector(
        '[aria-invalid="true"], input:not([type="hidden"]):not(:disabled), select, textarea'
    )?.focus();
    return true;
}

async function traer(url, opciones) {
    const respuesta = await fetch(url, opciones);
    const texto = await respuesta.text();
    return { respuesta, pagina: new DOMParser().parseFromString(texto, 'text/html') };
}

async function abrir(url) {
    if (!modal.open) {
        modal.querySelector('#modal-titulo').textContent = 'Cargando…';
        modalContenido.replaceChildren();
        modalMensajes.replaceChildren();
        modal.showModal();
    }
    const { respuesta, pagina } = await traer(url);
    // Sesion cerrada, pagina inexistente u otra cosa: abrirla normalmente
    if (!respuesta.ok || respuesta.redirected || !mostrar(pagina)) {
        return false;
    }
    return true;
}

async function volver() {
    pasos.pop();
    const anterior = pasos.at(-1);
    if (!anterior || !await abrir(anterior)) {
        modal.close();
    }
}

// Despues de guardar: actualiza la pantalla de atras sin recargarla
async function actualizarPantalla(mensajes) {
    const { pagina } = await traer(location.href);
    ['#resultados', '#mis-clases', '.tablero', '.cuenta'].forEach((selector) => {
        const actual = document.querySelector(`main ${selector}`);
        const nuevo = pagina.querySelector(`main ${selector}`);
        if (actual && nuevo) {
            actual.replaceWith(nuevo);
        }
    });
    document.querySelector('main .mensajes').replaceChildren(
        ...[...mensajes].map((mensaje) => mensaje.cloneNode(true))
    );
}

document.addEventListener('click', async (evento) => {
    if (evento.ctrlKey || evento.metaKey || evento.shiftKey) {
        return;
    }
    if (evento.target.closest('[data-cerrar-todo]')) {
        modal.close();
        return;
    }
    const enModal = modal.contains(evento.target);
    const enlace = evento.target.closest('a');
    if (!enlace) {
        return;
    }
    if (enModal && enlace.matches('[data-cerrar]')) {
        evento.preventDefault();
        modalMensajes.replaceChildren();
        volver();
    } else if (enlace.matches('[data-modal]') || (enModal && enlace.closest('.paginas'))) {
        evento.preventDefault();
        modalMensajes.replaceChildren();
        // Cambiar de pagina reemplaza el paso actual; una accion agrega otro
        if (enlace.closest('.paginas')) {
            const url = new URL(enlace.getAttribute('href'), pasos.at(-1)).href;
            pasos[pasos.length - 1] = url;
        } else {
            pasos.push(enlace.href);
        }
        if (!await abrir(pasos.at(-1))) {
            location.href = pasos.at(-1);
        }
    }
});

modalContenido.addEventListener('submit', async (evento) => {
    evento.preventDefault();
    const formulario = evento.target;
    const boton = evento.submitter;
    if (formulario.method === 'get') {  // Ordenar una columna
        const url = new URL(pasos.at(-1));
        url.search = new URLSearchParams(new FormData(formulario, boton));
        pasos[pasos.length - 1] = url.href;
        abrir(url.href);
        return;
    }
    boton.disabled = true;  // Evita enviar dos veces
    const { respuesta, pagina } = await traer(
        formulario.getAttribute('action') || pasos.at(-1),
        { method: 'POST', body: new FormData(formulario) }
    );
    if (!respuesta.redirected) {  // Hay errores: se muestran en la ventana
        modalMensajes.replaceChildren(...pagina.querySelectorAll('main .mensaje'));
        if (!mostrar(pagina)) {
            location.reload();
        }
        return;
    }
    const mensajes = pagina.querySelectorAll('main .mensaje');
    if (!pagina.querySelector('main .contenido')) {
        location.reload();  // Se cerro la sesion
        return;
    }
    await actualizarPantalla(mensajes);
    modalMensajes.replaceChildren(...mensajes);
    await volver();
});

modal.addEventListener('close', () => {
    pasos = [];
});

prepararBuscadores(document.querySelector('main'));
