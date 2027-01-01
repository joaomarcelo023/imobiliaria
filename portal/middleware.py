from django.conf import settings


class Politica:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            not settings.INDEX
            or request.path.startswith(
                ("/painel/", "/api/", "/admin/", "/minha-lista/", "/previa/")
            )
            or response.status_code >= 400
        ):
            response["X-Robots-Tag"] = "noindex"
        response["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if request.path.startswith("/admin/"):
            response["Permissions-Policy"] += ", unload=(self)"
        return response
