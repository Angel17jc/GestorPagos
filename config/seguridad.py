"""Cabeceras que limitan lo que el navegador puede hacer con nuestras páginas."""

from django.utils.cache import add_never_cache_headers

CSP = "; ".join(
    [
        "default-src 'none'",
        "script-src 'self'",
        "style-src 'self'",
        # data: el icono vacío y el código QR de la verificación en dos pasos.
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        # El recordatorio se envía aquí y redirige a WhatsApp; el navegador comprueba también eso.
        "form-action 'self' https://wa.me https://*.whatsapp.com",
        "base-uri 'none'",
        "frame-ancestors 'none'",
    ]
)


class CabecerasDeSeguridad:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=()"
        if request.user.is_authenticated:
            # En un equipo compartido, «atrás» no debe mostrar datos después de salir.
            add_never_cache_headers(response)
        return response
