from django.http import HttpResponse


def inicio(request):
    return HttpResponse("""<!doctype html>
<html lang="es">
<head><meta charset="utf-8"><title>Banco</title></head>
<body>
    <h1>Bienvenidos al Banco</h1>
    <p>Elegí una sección.</p>
    <a href="/cuentas/">Cuenta</a>
    <a href="/titulares/">Titulares</a>
    <a href="/geografica/">Geográfica</a>
</body>
</html>""", content_type="text/html; charset=utf-8")
