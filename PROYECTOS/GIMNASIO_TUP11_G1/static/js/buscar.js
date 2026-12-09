// Actualiza los resultados sin recargar: al escribir, filtrar, ordenar o
// cambiar de pagina. La busqueda y el orden los resuelve Django sobre todos
// los registros; aca solo se reemplaza la tabla.
const filtros = document.querySelector('form[data-dinamico]');
let espera;
let ultima = 0;

async function cargar(url) {
    const numero = ++ultima;
    const respuesta = await fetch(url);
    const texto = await respuesta.text();
    if (numero !== ultima) {
        return false;
    }
    const pagina = new DOMParser().parseFromString(texto, 'text/html');
    const nuevos = pagina.querySelector('#resultados');
    if (!nuevos) {
        // La sesion se cerro: recargar lleva a la pagina de ingreso
        location.reload();
        return false;
    }
    document.querySelector('#resultados').replaceWith(nuevos);
    // Cantidad de clases de cada dia, en la pantalla Inscribirme
    pagina.querySelectorAll('[data-cantidad]').forEach((nueva) => {
        document.getElementById(nueva.id).textContent = nueva.textContent;
    });
    history.replaceState(null, '', url);
    return true;
}

function armarUrl(orden) {
    const datos = new URLSearchParams(new FormData(filtros));
    if (orden) {
        datos.set('orden', orden);
    }
    return '?' + datos;
}

if (filtros) {
    filtros.addEventListener('input', () => {
        clearTimeout(espera);
        espera = setTimeout(() => {
            cargar(armarUrl(new URLSearchParams(location.search).get('orden')));
        }, 300);
    });

    // Clic en el titulo de una columna
    filtros.addEventListener('submit', async (evento) => {
        evento.preventDefault();
        clearTimeout(espera);
        const boton = evento.submitter;
        const orden = boton?.name === 'orden'
            ? boton.value
            : new URLSearchParams(location.search).get('orden');
        if (await cargar(armarUrl(orden)) && boton?.name === 'orden') {
            document.querySelector('#resultados th[aria-sort] button')?.focus();
        }
    });

    document.addEventListener('click', async (evento) => {
        const enlace = evento.target.closest('#resultados nav a');
        if (enlace && !evento.ctrlKey && !evento.metaKey && !evento.shiftKey) {
            evento.preventDefault();
            clearTimeout(espera);
            if (await cargar(enlace.href)) {
                document.querySelector('#resultados').focus();
            }
        }
    });
}
