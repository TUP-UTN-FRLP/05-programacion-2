from django.db import models

class Locacion(models.Model):
    nombre = models.CharField(max_length=100)
    direccion = models.CharField(max_length=200)
    ciudad = models.ForeignKey('Ciudad', on_delete=models.PROTECT)

    class Meta:
        verbose_name = "Locación"
        verbose_name_plural = "Locaciones"
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

class Provincia(models.Model):
    nombre = models.CharField(max_length=100)
    pais = models.ForeignKey('Pais', on_delete=models.PROTECT)
    
    class Meta:
        verbose_name = "Provincia"
        verbose_name_plural = "Provincias"
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

class Ciudad(models.Model):
    nombre = models.CharField(max_length=100)
    cod_postal = models.CharField(max_length=10)
    provincia = models.ForeignKey('Provincia', on_delete=models.PROTECT)

    class Meta:
        verbose_name = "Ciudad"
        verbose_name_plural = "Ciudades"
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['nombre', 'provincia'],
            name='unique_ciudad_provincia')
        ]

    def __str__(self):
        return self.nombre

class Pais(models.Model):
    nombre = models.CharField(max_length=100, unique=True)    

    class Meta:
        verbose_name = "País"
        verbose_name_plural = "Países"
        ordering = ['nombre']

    def __str__(self):
        return self.nombre
