/*
 * Campos de contraseña (Consorcio Sur).
 *
 * 1) Ojito: a cada <input type="password"> le agrega un botón para ver u ocultar
 *    lo que se escribe.
 * 2) Checklist: en el campo de contraseña nueva (data-checklist) marca en vivo
 *    las reglas que se cumplen.
 *
 * Todo lo que necesita lo recibe con atributos data-* que pone el formulario en
 * Python (consorcio/formularios.py). Es solo una ayuda: el que valida de verdad
 * es el servidor, con AUTH_PASSWORD_VALIDATORS.
 * Se carga con defer, así que el HTML ya está listo cuando corre.
 */
(function () {
  'use strict';

  // ---------------------------------------------------------------- ojito
  function agregarOjito(input) {
    var grupo = document.createElement('div');
    grupo.className = 'input-group';
    if (input.classList.contains('is-invalid')) {
      // Solo para el borde rojo del botón. Sin 'has-validation': el mensaje de
      // error queda fuera del grupo (debajo), y esa clase dejaría el input redondeado.
      grupo.classList.add('input-group-invalido');
    }
    input.parentNode.insertBefore(grupo, input);
    grupo.appendChild(input);

    var boton = document.createElement('button');
    boton.type = 'button';                   // type=button: tocarlo NO envía el form
    boton.className = 'btn btn-ojito';
    if (input.id) {
      boton.setAttribute('aria-controls', input.id);
    }
    var icono = document.createElement('i');
    icono.setAttribute('aria-hidden', 'true');
    boton.appendChild(icono);
    grupo.appendChild(boton);

    function mostrar(visible) {
      input.type = visible ? 'text' : 'password';
      icono.className = visible ? 'bi bi-eye-slash' : 'bi bi-eye';
      boton.setAttribute('aria-pressed', visible ? 'true' : 'false');
      boton.setAttribute('aria-label', visible ? 'Ocultar contraseña' : 'Mostrar contraseña');
    }

    // Un <button> real: con el teclado se activa con Enter o Espacio sin código extra.
    boton.addEventListener('click', function () {
      mostrar(input.type === 'password');
    });
    // Al enviar, vuelve a password: así el navegador la trata como contraseña
    // (por ejemplo, para ofrecer guardarla).
    if (input.form) {
      input.form.addEventListener('submit', function () { mostrar(false); });
    }
    mostrar(false);
  }

  // ------------------------------------------------------------ checklist
  function porId(id) {
    return id ? document.getElementById(id) : null;
  }

  function iniciarChecklist(input) {
    var lista = porId(input.dataset.checklist);
    if (!lista) {
      return;
    }
    var confirmacion = porId(input.dataset.confirmacion);
    var largoMinimo = parseInt(input.dataset.largoMinimo || '0', 10);
    var camposUsuario = (input.dataset.camposUsuario || '').split(' ').map(porId).filter(Boolean);
    var valoresFijos = input.dataset.valoresUsuario ? JSON.parse(input.dataset.valoresUsuario) : [];

    // Aproximación de UserAttributeSimilarityValidator: que la contraseña no
    // contenga el usuario, el nombre ni la parte del email antes de la @.
    // Se ignoran los datos de menos de 3 letras (darían falsos avisos).
    function datosDelUsuario() {
      var valores = valoresFijos.concat(camposUsuario.map(function (campo) { return campo.value; }));
      var partes = [];
      valores.forEach(function (valor) {
        valor = String(valor).split('@')[0].toLowerCase();
        valor.split(/\s+/).concat([valor]).forEach(function (parte) {
          parte = parte.trim();
          if (parte.length >= 3 && partes.indexOf(parte) === -1) {
            partes.push(parte);
          }
        });
      });
      return partes;
    }

    // Una función por regla (data-regla del <li>). 'comun' no está: solo la
    // puede chequear el servidor.
    var reglas = {
      largo: function (clave) {
        return clave.length >= largoMinimo;
      },
      numerico: function (clave) {
        return clave.length > 0 && !/^\d+$/.test(clave);
      },
      similitud: function (clave) {
        var minuscula = clave.toLowerCase();
        return clave.length > 0 && datosDelUsuario().every(function (dato) {
          return minuscula.indexOf(dato) === -1;
        });
      },
      coincide: function (clave) {
        return clave.length > 0 && confirmacion !== null && confirmacion.value === clave;
      }
    };

    function marcar(item, cumplida) {
      if (item.dataset.cumplida === String(cumplida)) {
        return;           // sin cambios: no se toca el DOM (aria-live no repite)
      }
      item.dataset.cumplida = String(cumplida);
      item.classList.toggle('cumplida', cumplida);
      item.querySelector('.bi').className = cumplida ? 'bi bi-check-circle-fill' : 'bi bi-circle';
      item.querySelector('.estado-regla').textContent = cumplida ? ' (cumplida)' : ' (pendiente)';
    }

    function actualizar() {
      var clave = input.value;
      lista.querySelectorAll('li[data-regla]').forEach(function (item) {
        var regla = reglas[item.dataset.regla];
        if (regla) {
          marcar(item, regla(clave));
        }
      });
    }

    [input, confirmacion].concat(camposUsuario).forEach(function (campo) {
      if (campo) {
        campo.addEventListener('input', actualizar);
      }
    });
    actualizar();
  }

  document.querySelectorAll('input[type="password"]').forEach(agregarOjito);
  document.querySelectorAll('input[data-checklist]').forEach(iniciarChecklist);
})();
