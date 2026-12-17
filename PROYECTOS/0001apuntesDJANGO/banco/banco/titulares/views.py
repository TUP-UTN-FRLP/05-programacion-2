from django.http import HttpResponse


def inicio(request):
    return HttpResponse(
        "Titulares del Banco", content_type="text/plain; charset=utf-8"
    )
