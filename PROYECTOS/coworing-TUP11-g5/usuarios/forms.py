"""
Formularios de autenticación, registro y administración jerárquica de usuarios.

Implementa:
1. LoginUsuarioComunForm y RegistroUsuarioComunForm para la vista de Acceso común.
2. LoginAdministradorForm (formulario extendido con validación de credenciales de staff:
   usuario, contraseña, DNI, legajo administrativo, código de seguridad y rol).
3. CreacionUsuarioJerarquicoForm (gestor de alta de usuarios adaptado al Nivel 2 o Nivel 3).
"""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from .models import CustomUser
from .validadores import (
    validador_codigo_staff,
    validador_dni_argentino,
    validador_legajo_staff,
)


class LoginUsuarioComunForm(forms.Form):
    """Formulario de inicio de sesión estándar para Usuarios Comunes (Nivel 1)."""

    username = forms.CharField(
        max_length=150,
        label='Nombre de usuario',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese su nombre de usuario',
            'autocomplete': 'username',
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
        username = cleaned_data.get('username')
        password = cleaned_data.get('password')

        if username and password:
            self.user_cache = authenticate(
                self.request,
                username=username,
                password=password
            )
            if self.user_cache is None:
                raise ValidationError(
                    'Nombre de usuario o contraseña incorrectos. Verifique sus datos.'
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


class LoginAdministradorForm(forms.Form):
    """
    Formulario de acceso extendido exclusivo para Administradores (Nivel 2)
    y Superadministradores (Nivel 3).

    Exige credenciales adicionales (DNI, Legajo Administrativo, Código de Seguridad
    de Staff y Nivel de Jerarquía) para validar que el usuario pertenece al staff
    o es superusuario antes de autorizar la sesión administrativa.
    """

    OPCIONES_NIVEL_STAFF = [
        (CustomUser.NivelJerarquia.NIVEL_2_ADMIN, 'Administrador'),
        (CustomUser.NivelJerarquia.NIVEL_3_SUPERADMIN, 'Superadministrador'),
    ]

    username = forms.CharField(
        max_length=150,
        label='Usuario corporativo',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Usuario administrativo',
        })
    )
    password = forms.CharField(
        label='Contraseña administrativa',
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Contraseña de la cuenta',
        })
    )
    dni = forms.CharField(
        max_length=8,
        validators=[validador_dni_argentino],
        label='DNI del funcionario',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'DNI registrado sin puntos',
        })
    )
    legajo_staff = forms.CharField(
        max_length=12,
        validators=[validador_legajo_staff],
        label='Legajo administrativo',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Formato ADM-XXXX o SUP-XXXX',
        })
    )
    codigo_seguridad_staff = forms.CharField(
        max_length=30,
        validators=[validador_codigo_staff],
        label='Código de seguridad administrativo',
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Clave alfanumérica de autorización',
        })
    )
    nivel_solicitado = forms.TypedChoiceField(
        choices=OPCIONES_NIVEL_STAFF,
        coerce=int,
        label='Rol administrativo declarado',
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        """
        Verifica en el servidor:
        1. Usuario y contraseña válidos.
        2. Pertenencia efectiva al staff o superusuarios (Nivel 2 o Nivel 3).
        3. Coincidencia exacta de DNI, Legajo Administrativo, Código de Seguridad
           y Nivel de Jerarquía declarado.
        """
        cleaned_data = super().clean()
        username = cleaned_data.get('username')
        password = cleaned_data.get('password')
        dni = cleaned_data.get('dni')
        legajo_staff = cleaned_data.get('legajo_staff')
        codigo_seguridad = cleaned_data.get('codigo_seguridad_staff')
        nivel_solicitado = cleaned_data.get('nivel_solicitado')

        if username and password:
            usuario = authenticate(self.request, username=username, password=password)
            if usuario is None:
                raise ValidationError(
                    'Credenciales primarias inválidas: usuario o contraseña incorrectos.'
                )

            if not usuario.tiene_acceso_administrativo or not usuario.is_staff:
                raise ValidationError(
                    'Acceso denegado: Su cuenta de Usuario no posee privilegios '
                    'de Administrador ni Superadministrador.'
                )

            if dni and usuario.dni != dni.strip():
                raise ValidationError(
                    'El DNI ingresado no coincide con el registrado en el legajo del funcionario.'
                )

            if legajo_staff and usuario.legajo_staff != legajo_staff.strip().upper():
                raise ValidationError(
                    'El Legajo Administrativo no corresponde al usuario autenticado.'
                )

            if codigo_seguridad and usuario.codigo_seguridad_staff != codigo_seguridad.strip():
                raise ValidationError(
                    'El Código de Seguridad ingresado es incorrecto.'
                )

            if nivel_solicitado and usuario.nivel_jerarquia != int(nivel_solicitado):
                rol_asignado = (
                    'Superadministrador' if usuario.es_superadministrador else 'Administrador'
                )
                raise ValidationError(
                    f'El rol seleccionado no coincide con el rol asignado '
                    f'a su cuenta ({rol_asignado}).'
                )

            self.user_cache = usuario

        return cleaned_data

    def get_user(self):
        """Retorna el usuario administrativo validado."""
        return self.user_cache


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
