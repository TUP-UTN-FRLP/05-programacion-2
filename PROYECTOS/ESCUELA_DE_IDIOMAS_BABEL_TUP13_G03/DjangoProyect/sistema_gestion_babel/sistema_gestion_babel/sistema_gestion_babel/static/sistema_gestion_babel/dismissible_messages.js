document.addEventListener("click", (event) => {
  if (!(event.target instanceof Element)) {
    return;
  }

  const closeButton = event.target.closest("[data-dismiss-message]");
  const message = closeButton?.closest("[data-dismissible-message]");
  message?.remove();
});
