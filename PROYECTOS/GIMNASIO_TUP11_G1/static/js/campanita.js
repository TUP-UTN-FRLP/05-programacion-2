// Al abrir la campanita, marca las notificaciones como leidas.
const campanita = document.querySelector('#campanita');

if (campanita) {
    campanita.addEventListener('shown.bs.dropdown', () => {
        const numero = campanita.querySelector('.badge');
        if (numero) {
            numero.remove();
            fetch(campanita.dataset.url, {
                method: 'POST',
                headers: { 'X-CSRFToken': campanita.dataset.token },
            });
        }
    });
}
