from django.core.management.base import BaseCommand
from geografia.models import Ciudad, Pais, Provincia


DATOS_ARGENTINA = {
    "Buenos Aires": [
        "La Plata",
        "Berisso",
        "Ensenada",
        "Mar del Plata",
        "Bahía Blanca",
        "Tandil",
        "Quilmes",
        "Avellaneda",
        "Lanús",
        "Lomas de Zamora",
        "Morón",
        "San Isidro",
        "Tigre",
        "Pilar",
    ],
    "Ciudad Autónoma de Buenos Aires": [
        "CABA",
    ],
    "Córdoba": [
        "Córdoba",
        "Villa Carlos Paz",
        "Río Cuarto",
        "Villa María",
        "San Francisco",
    ],
    "Santa Cruz": [
        "Río Gallegos",
        "Caleta Olivia",
        "Puerto Deseado",
    ],
    "Santa Fe": [
        "Santa Fe",
        "Rosario",
        "Rafaela",
        "Venado Tuerto",
        "Reconquista",
    ],
    "Mendoza": [
        "Mendoza",
        "Godoy Cruz",
        "Guaymallén",
        "San Rafael",
        "Luján de Cuyo",
    ],
    "Tucumán": [
        "San Miguel de Tucumán",
        "Yerba Buena",
        "Tafí Viejo",
    ],
    "Salta": [
        "Salta",
        "San Ramón de la Nueva Orán",
        "Tartagal",
    ],
    "Entre Ríos": [
        "Paraná",
        "Concordia",
        "Gualeguaychú",
    ],
    "Neuquén": [
        "Neuquén",
        "San Martín de los Andes",
        "Villa La Angostura",
    ],
    "Río Negro": [
        "Viedma",
        "San Carlos de Bariloche",
        "General Roca",
        "Cipolletti",
    ],
    "San Juan": [
        "San Juan",
        "Cañada de Gómez",
        "Río Tercero",
    ],
    "Misiones": [
        "Posadas",
        "Montecarlo",
        "Eldorado",
    ],
    "Chubut": [
        "Rawson",
        "San Carlos de Bariloche",
    ],
    "Chaco": [
        "Resistencia",
        "Fontana",
        "Villa General Güemes",
    ],
    "Corrientes": [
        "Corrientes",
        "San Roque",
        "Curuzú Cuatiá",
    ],
    "La Pampa": [
        "Santa Rosa",
        "General José de San Martín",
        "Coronel Hilario Lagos",
    ],
    "Tierra del Fuego": [
        "Ushuaia",
        "Río Grande",
    ],
    "Santa Fe": [
        "Santa Fe",
        "Rosario",
        "Rafaela",
        "Venado Tuerto",
        "Reconquista",
    ],
    "San Luis": [
        "San Luis",
        "Villa Mercedes",
        "Merlo",
    ],
    "Jujuy": [
        "San Salvador de Jujuy",
        "Libertador General San Martin",
        "Yavi",
    ],
    "Formosa": [
        "Formosa",
        "Clorinda",
        "Pirané",
    ],
    "Santiago del Estero": [
        "Santiago del Estero",
        "La Banda",
        "Añatuya",
    ],
    "Catamarca": [
        "San Fernando del Valle de Catamarca",
        "Belén",
        "Santa María",
    ],
}


class Command(BaseCommand):
    help = "Precarga Argentina con sus provincias y ciudades principales"

    def handle(self, *args, **options):
        pais, _ = Pais.objects.get_or_create(nombre="Argentina")

        total_provincias = 0
        total_ciudades = 0

        for nombre_provincia, ciudades in DATOS_ARGENTINA.items():
            provincia, creada_prov = Provincia.objects.get_or_create(
                nombre=nombre_provincia,
                pais=pais,
            )
            if creada_prov:
                total_provincias += 1

            for nombre_ciudad in ciudades:
                _, creada_ciu = Ciudad.objects.get_or_create(
                    nombre=nombre_ciudad,
                    provincia=provincia,
                )
                if creada_ciu:
                    total_ciudades += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Listo: {total_provincias} provincias y {total_ciudades} ciudades agregadas."
            )
        )
