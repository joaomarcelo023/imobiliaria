from django.contrib import admin
from django.urls import path, re_path
from django.conf.urls.static import static
from portal.views import *
from django.urls import include

from portal.pesquisa import web

from portal import mapa

urlpatterns = [
    path("mapa/", page, {"tela": "mapa"}),
    path("api/mapa/pontos/", mapa.pontos),
    path("api/mapa/cards/", mapa.cards),
    path("api/mapa/referencias/", mapa.referencias),
    path("painel/mapa/", mapa.carteira),
    path("pesquisa/interpretar/", web.pesquisa),
    path("pesquisa/sugestoes/", web.sugestoes),
    path("painel/pesquisa/", web.pesquisa, {"simular": True}),
    path("painel/", include("portal.painel")),
    path("favicon.ico", favicon),
    path("admin/", admin.site.urls),
    path("", page),
    path("imoveis/", page, {"tela": "lista"}),
    path("selecao/<slug:slug>/", page, {"tela": "lista"}),
    path("imovel/<slug:codigo>/<slug:slug>/", page, {"tela": "ficha"}),
    path("previa/<slug:codigo>/", page, {"tela": "previa"}),
    path("condominios/", page, {"tela": "condominios"}),
    path("condominio/<slug:slug>/", page, {"tela": "condominio"}),
    path("minha-lista/", page, {"tela": "minha"}),
    path("privacidade/", page, {"tela": "privacidade"}),
    path("pagina/<slug:slug>/", page, {"tela": "pagina"}),
    path("api/imoveis/contagem/", contagem),
    path("api/lista/", lote),
    path("api/visita/", registrar),
    path("robots.txt", robots),
    path("sitemap.xml", sitemap),
    re_path(r"^(?P<mod>venda|aluguel)/(?P<tipo>[-\w]+)/$", page, {"tela": "lista"}),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
