from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Invitacion, Usuario


class InvitacionForm(forms.ModelForm):
    class Meta:
        model = Invitacion
        fields = ["para"]


class CrearCuentaForm(UserCreationForm):
    class Meta:
        model = Usuario
        fields = ["username"]
