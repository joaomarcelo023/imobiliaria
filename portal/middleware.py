from django.conf import settings


class Politica:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            not settings.INDEX
            or request.path.startswith(
                (
                    "/pesquisa/",
                    "/painel/",
                    "/api/",
                    "/admin/",
                    "/minha-lista/",
                    "/previa/",
                )
            )
            or response.status_code >= 400
        ):
            response["X-Robots-Tag"] = "noindex"
        response["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if getattr(response, "pode_ditar", False):
            response["Permissions-Policy"] = (
                "geolocation=(), microphone=(self), on-device-speech-recognition=(self), camera=()"
            )
        if request.path in ("/", "/mapa/") and response.status_code == 200:
            response["Permissions-Policy"] = response["Permissions-Policy"].replace(
                "geolocation=()", "geolocation=(self)"
            )
        if request.path.startswith("/admin/"):
            response["Permissions-Policy"] += ", unload=(self)"
        return response
