// Si el navegador muestra una copia guardada al ir hacia atras, la actualiza.
window.addEventListener('pageshow', (evento) => {
    if (evento.persisted) {
        location.reload();
    }
});
