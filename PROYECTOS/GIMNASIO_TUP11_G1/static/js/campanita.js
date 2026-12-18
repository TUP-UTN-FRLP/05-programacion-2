// Notificaciones en tiempo real: cada 3 segundos pregunta si hay algo nuevo.
const campanita = document.querySelector('#campanita');

if (campanita) {
    const lista = document.querySelector('#notificaciones');
    const sinLeer = document.querySelector('#sin-leer');
    const cartel = document.querySelector('#cartel');
    const { novedades, leidas, limpiar, token } = campanita.dataset;
    let ultima = campanita.dataset.ultima;

    function enviar(url) {
        return fetch(url, { method: 'POST', headers: { 'X-CSRFToken': token } });
    }

    function marcarLeidas() {
        if (!sinLeer.hidden) {
            sinLeer.hidden = true;
            enviar(leidas);
        }
    }

    async function actualizarClases() {
        // Si cancelaron una clase, desaparece sin recargar la pagina
        const actuales = document.querySelectorAll('#mis-clases, #resultados');
        if (!actuales.length) {
            return;
        }
        const texto = await (await fetch(location.href)).text();
        const pagina = new DOMParser().parseFromString(texto, 'text/html');
        actuales.forEach((parte) => {
            const nueva = pagina.getElementById(parte.id);
            if (nueva) {
                document.getElementById(parte.id)?.replaceWith(nueva);
            }
        });
    }

    async function consultar() {
        if (document.hidden) {
            return;
        }
        const respuesta = await fetch(novedades);
        if (respuesta.redirected || !respuesta.ok) {
            clearInterval(reloj);  // Se cerro la sesion
            return;
        }
        const datos = await respuesta.json();
        sinLeer.textContent = datos.sin_leer;
        sinLeer.hidden = !datos.sin_leer;
        if (String(datos.ultima) === ultima) {
            return;
        }
        ultima = String(datos.ultima);
        lista.innerHTML = datos.html;
        if (lista.matches(':popover-open')) {
            marcarLeidas();
        } else if (datos.sin_leer) {
            cartel.querySelector('strong').textContent = datos.titulo;
            cartel.showPopover();
        }
        actualizarClases();
    }

    const consultarSinFallar = () => consultar().catch(() => {});
    const reloj = setInterval(consultarSinFallar, 3000);
    document.addEventListener('visibilitychange', consultarSinFallar);

    lista.addEventListener('toggle', (evento) => {
        if (evento.newState === 'open') {
            cartel.hidePopover();
            marcarLeidas();
        }
    });

    // Numeros de pagina y boton Limpiar
    lista.addEventListener('click', async (evento) => {
        const boton = evento.target.closest('button');
        if (!boton) {
            return;
        }
        if (boton.matches('[data-limpiar]')) {
            await enviar(limpiar);
        }
        const datos = await (await fetch(`${novedades}?page=${boton.dataset.pagina ?? 1}`)).json();
        ultima = String(datos.ultima);
        lista.innerHTML = datos.html;
    });
}
