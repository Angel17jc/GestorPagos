from django import forms

from .models import Persona
from .telefonos import normalizar


class PersonaForm(forms.ModelForm):
    # El campo del modelo mide lo que ocupa ya normalizado; aquí se admiten espacios y guiones.
    whatsapp = forms.CharField(
        label="WhatsApp",
        max_length=30,
        required=False,
        help_text=Persona._meta.get_field("whatsapp").help_text,
        widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "off"}),
    )

    class Meta:
        model = Persona
        fields = ["nombre", "whatsapp"]

    def clean_whatsapp(self):
        texto = self.cleaned_data["whatsapp"]
        return normalizar(texto) if texto else ""
