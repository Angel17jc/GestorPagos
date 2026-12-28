from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, UpdateView

from tarjetas.models import Tarjeta

from .forms import CompraForm
from .models import Compra


def lista(request):
    compras = Compra.objects.con_detalle()
    return render(
        request,
        "compras/lista.html",
        {
            "pendientes": [compra for compra in compras if not compra.terminada],
            "terminadas": [compra for compra in compras if compra.terminada],
            "hay_tarjetas": Tarjeta.objects.activas().exists(),
        },
    )


class Detalle(DetailView):
    queryset = Compra.objects.con_detalle()
    template_name = "compras/detalle.html"


class Formulario(SuccessMessageMixin):
    model = Compra
    form_class = CompraForm
    template_name = "compras/formulario.html"

    def get_success_url(self):
        return reverse("compras:detalle", args=[self.object.pk])


class Crear(Formulario, CreateView):
    success_message = "Compra «%(descripcion)s» registrada."

    def get_initial(self):
        return {"fecha": timezone.localdate()}


class Editar(Formulario, UpdateView):
    success_message = "Cambios guardados en «%(descripcion)s»."


class Borrar(SuccessMessageMixin, DeleteView):
    model = Compra
    template_name = "compras/borrar.html"
    success_url = reverse_lazy("compras:lista")
    success_message = "Compra borrada."
