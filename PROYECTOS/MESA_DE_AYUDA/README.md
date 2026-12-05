# TUP11 - Grupo 2
# Proyecto: Mesa de ayuda

Integrantes:

RUBIO Nahuel - 36608 - nahuel-sng

COURTIS Pablo - 36862 - kourtis23

ZUALET Rodolfo - 36622 - rzualet

REYNA Sofia - 36600 - sofiabelenreyna-a11y

## Tema
La Mesa de ayuda es un sistema donde los usuarios abren tickets cuando
tienen un problema, y el personal de soporte los atiende hasta resolverlos.

## Apps y entidades
- usuarios: Usuario (nombre, legajo, email, rol) y Rol
- categorias: Categoria (nombre, prioridad)
- tickets: Ticket (usuario, categoría, descripción, estado, fecha),
  Comentario y Asignacion

La app tickets depende de usuarios y categorias. Esas dos apps no se
conocen entre sí.

## Reglas de negocio
1. Los estados tienen un orden fijo: abierto -> en curso -> cerrado.
2. No se puede cerrar un ticket sin respuesta.