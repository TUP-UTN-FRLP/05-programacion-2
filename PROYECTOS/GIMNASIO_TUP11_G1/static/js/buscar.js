// Actualiza los resultados mientras se escribe, sin recargar la pagina.
document.querySelectorAll('form[data-dinamico]').forEach((form) => {
    let espera;
    let ultima = 0;

    async function buscar() {
        const numero = ++ultima;
        const url = '?' + new URLSearchParams(new FormData(form));
        const respuesta = await fetch(url);
        const texto = await respuesta.text();
        const pagina = new DOMParser().parseFromString(texto, 'text/html');
        const nuevos = pagina.querySelector('#resultados');
        if (numero !== ultima) {
            return;
        }
        if (!nuevos) {
            // La sesion se cerro: recargar lleva a la pagina de ingreso
            location.reload();
            return;
        }
        document.querySelector('#resultados').replaceWith(nuevos);
        history.replaceState(null, '', url);
    }

    form.addEventListener('input', () => {
        clearTimeout(espera);
        espera = setTimeout(buscar, 300);
    });
});
