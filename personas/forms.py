from django import forms

from cuentas.models import Usuario

from .mensajes import MAXIMO, PLANTILLA, validar_plantilla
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

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.dueno = usuario

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"]
        # Django no comprueba aquí la restricción de la base: incluye al dueño, que no se edita.
        otras = Persona.objects.de(self.instance.dueno).exclude(pk=self.instance.pk)
        if otras.filter(nombre__iexact=nombre).exists():
            raise forms.ValidationError("Ya tienes a alguien con ese nombre, activo o archivado.")
        return nombre

    def clean_whatsapp(self):
        texto = self.cleaned_data["whatsapp"]
        return normalizar(texto) if texto else ""


class TextoField(forms.CharField):
    """Texto de varias líneas; los navegadores envían los saltos como \\r\\n."""

    widget = forms.Textarea(attrs={"rows": 9})

    def to_python(self, value):
        return super().to_python(value).replace("\r\n", "\n")


class RecordatorioForm(forms.Form):
    mensaje = TextoField(max_length=MAXIMO, help_text="Puedes cambiarlo antes de enviarlo.")


class PlantillaForm(forms.ModelForm):
    mensaje_cobro = TextoField(
        label="Mensaje",
        max_length=MAXIMO,
        required=False,
        validators=[validar_plantilla],
        help_text="Si lo dejas vacío, vuelve el mensaje de fábrica.",
    )

    class Meta:
        model = Usuario
        fields = ["mensaje_cobro"]

    def clean_mensaje_cobro(self):
        # Sin cambios no se guarda una copia: así recibe las mejoras del mensaje de fábrica.
        texto = self.cleaned_data["mensaje_cobro"]
        return "" if texto == PLANTILLA else texto
