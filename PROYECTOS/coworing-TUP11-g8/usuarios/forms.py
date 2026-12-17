"""
Formularios de autenticación, registro y administración jerárquica de usuarios.

Implementa:
1. LoginUsuarioComunForm y RegistroUsuarioComunForm para el acceso común.
2. CreacionUsuarioJerarquicoForm para altas adaptadas al Nivel 2 o Nivel 3.
"""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from .models import CustomUser


class LoginUsuarioComunForm(forms.Form):
    """Formulario único de inicio de sesión para todos los niveles de usuario."""

    email = forms.EmailField(
        label='Correo electrónico',
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese su correo electrónico',
            'autocomplete': 'email',
        })
    )
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese su contraseña',
            'autocomplete': 'current-password',
        })
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        """Autentica las credenciales ingresadas por el usuario."""
        cleaned_data = super().clean()
        email = cleaned_data.get('email')
        password = cleaned_data.get('password')

        if email and password:
            coincidencias = CustomUser.objects.filter(email__iexact=email)
            if coincidencias.count() != 1:
                raise ValidationError(
                    'Correo electrónico o contraseña incorrectos. Verifique sus datos.'
                )

            usuario = coincidencias.get()
            self.user_cache = authenticate(
                self.request,
                username=usuario.username,
                password=password,
            )
            if self.user_cache is None:
                raise ValidationError(
                    'Correo electrónico o contraseña incorrectos. Verifique sus datos.'
                )
            if not self.user_cache.is_active:
                raise ValidationError('Esta cuenta de usuario se encuentra inactiva.')

        return cleaned_data

    def get_user(self):
        """Retorna la instancia de CustomUser autenticada."""
        return self.user_cache


class RegistroUsuarioComunForm(UserCreationForm):
    """
    Formulario público para que un nuevo miembro cree un perfil de
    Usuario Común (Nivel 1) desde la pantalla de Acceso.
    """

    class Meta:
        model = CustomUser
        fields = (
            'username',
            'first_name',
            'last_name',
            'email',
            'dni',
            'telefono',
            'empresa_o_profesion',
        )
        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: mgarcia',
            }),
            'first_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nombre',
            }),
            'last_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Apellido',
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'correo@ejemplo.com',
            }),
            'dni': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '7 u 8 dígitos sin puntos (ej: 40123456)',
            }),
            'telefono': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '+54 221 555-0101',
            }),
            'empresa_o_profesion': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Estudio Contable / Desarrollador Freelance',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Mínimo 8 caracteres',
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Repita la contraseña',
        })

    def save(self, commit=True):
        """Fuerza estrictamente el Nivel 1 (Usuario Común) en cualquier registro público."""
        usuario = super().save(commit=False)
        usuario.nivel_jerarquia = CustomUser.NivelJerarquia.NIVEL_1_COMUN
        usuario.is_staff = False
        usuario.is_superuser = False
        usuario.legajo_staff = None
        usuario.codigo_seguridad_staff = ''
        if commit:
            usuario.save()
        return usuario


class CreacionUsuarioJerarquicoForm(UserCreationForm):
    """
    Formulario utilizado en el Dashboard Administrativo para dar de alta usuarios.

    Aplica la restricción estricta de jerarquía:
    - Si el operador es Nivel 2 (Administrador): solo puede crear Usuarios Comunes (Nivel 1).
    - Si el operador es Nivel 3 (Superadministrador): puede crear tanto Usuarios Comunes
      (Nivel 1) como Administradores (Nivel 2).
    """

    class Meta:
        model = CustomUser
        fields = (
            'username',
            'first_name',
            'last_name',
            'email',
            'dni',
            'telefono',
            'empresa_o_profesion',
            'nivel_jerarquia',
            'legajo_staff',
            'codigo_seguridad_staff',
        )
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre de usuario'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Apellido'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'correo@dominio.com'}),
            'dni': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '7 u 8 dígitos'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+54 221 ...'}),
            'empresa_o_profesion': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Empresa / Área'}),
            'nivel_jerarquia': forms.Select(attrs={'class': 'form-select'}),
            'legajo_staff': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Solo para Administrador (ADM-XXXX)',
            }),
            'codigo_seguridad_staff': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Solo para Administrador (ej: STAFF-2026)',
            }),
        }

    def __init__(self, operador=None, *args, **kwargs):
        self.operador = operador
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Contraseña inicial (mín. 8 caracteres)',
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Confirmar contraseña inicial',
        })

        # Filtrar opciones de nivel_jerarquia según el nivel del operador en sesión
        if self.operador and self.operador.es_superadministrador:
            self.fields['nivel_jerarquia'].choices = [
                (CustomUser.NivelJerarquia.NIVEL_1_COMUN, 'Usuario'),
                (CustomUser.NivelJerarquia.NIVEL_2_ADMIN, 'Administrador'),
            ]
        else:
            self.fields['nivel_jerarquia'].choices = [
                (CustomUser.NivelJerarquia.NIVEL_1_COMUN, 'Usuario'),
            ]
            self.fields['legajo_staff'].disabled = True
            self.fields['codigo_seguridad_staff'].disabled = True

    def clean(self):
        """Valida que el operador no viole la jerarquía de creación de usuarios."""
        cleaned_data = super().clean()
        nivel_elegido = cleaned_data.get('nivel_jerarquia')

        if self.operador:
            if self.operador.es_administrador and nivel_elegido != CustomUser.NivelJerarquia.NIVEL_1_COMUN:
                raise ValidationError(
                    'Restricción estricta: Como Administrador solo tiene permiso '
                    'para crear Usuarios.'
                )
            if self.operador.es_superadministrador and nivel_elegido == CustomUser.NivelJerarquia.NIVEL_3_SUPERADMIN:
                raise ValidationError(
                    'Desde el gestor operativo se crean Usuarios y Administradores.'
                )

        if nivel_elegido == CustomUser.NivelJerarquia.NIVEL_1_COMUN:
            cleaned_data['legajo_staff'] = None
            cleaned_data['codigo_seguridad_staff'] = ''

        return cleaned_data

    def save(self, commit=True):
        """Asigna el operador creador y ejecuta las validaciones del modelo antes de guardar."""
        usuario = super().save(commit=False)
        if self.operador and self.operador.pk:
            usuario.creado_por = self.operador
        if commit:
            usuario.save()
        return usuario
