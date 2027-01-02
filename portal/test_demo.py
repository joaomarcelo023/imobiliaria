from pathlib import Path
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from .demo import foto
from .models import (
    Bairro,
    Condominio,
    Configuracao,
    Foto,
    Imovel,
    Oferta,
    Story,
    Tipo,
    Visita,
    ExibicaoDemo,
)
from .catalogo import catalogo


@override_settings(DEMO=False, INDEX=True, ORIGIN="https://example.org")
class AlternarExemplos(TestCase):
    endpoint = "/painel/visual/demo/"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.enterClassContext(override_settings(MEDIA_ROOT=Path(tmp.name)))

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", base=True)
        Configuracao.objects.update(whatsapp="5521000000000", marca="Marca real")
        cls.admin = get_user_model().objects.create_superuser("gestor")
        bairro = Bairro.objects.create(nome="Alto", slug="alto")
        dados = dict(bairro=bairro, descricao="Moradia real", situacao="publicado")
        c = Condominio.objects.create(
            codigo="DEMO-C1",
            titulo="Real",
            slug="demo-residencial-cedros",
            capa=foto(17),
            **dados
        )
        for codigo in ["0001", "DEMO-0001"]:
            o = Imovel.objects.create(
                codigo=codigo,
                slug="casa-real",
                titulo="Casa real",
                tipo=Tipo.objects.get(slug="casa"),
                condominio=c,
                capa=foto(2),
                **dados
            )
            a = Oferta.objects.create(imovel=o, modalidade="venda", preco=800000)
            Story.objects.create(imovel=o, modalidade="venda")
            Foto.objects.create(imovel=o, arquivo=foto(2, 1))
            Visita.objects.create(oferta=a, sessao="teste")
        cls.real = o
        cls.cond = c

    def setUp(self):
        self.client.force_login(self.admin)

    def estado_real(self):
        return [
            list(q.order_by("pk").values())
            for q in [
                Imovel.objects.filter(demo=False),
                Condominio.objects.filter(demo=False),
                Oferta.objects.filter(imovel__demo=False),
                Foto.objects.filter(imovel__demo=False),
                Story.objects.filter(imovel__demo=False),
                Visita.objects.all(),
                Configuracao.objects.all(),
                Bairro.objects.filter(demo=False),
            ]
        ]

    def mudar(self, acao):
        self.assertRedirects(
            self.client.post(self.endpoint, {"acao": acao}),
            "/painel/visual/",
            fetch_redirect_response=False,
        )

    def test_misto(self):
        original = self.estado_real()
        self.assertEqual(len(catalogo()[0]), 2)
        self.mudar("ativar")
        self.assertEqual(self.estado_real(), original)
        self.assertEqual(len(catalogo()[0]), 18)
        self.assertEqual(len(catalogo()[1]), 4)
        exemplo = Imovel.objects.filter(demo=True).first()
        self.assertNotEqual(exemplo.condominio, self.cond)
        self.assertTrue(exemplo.condominio.demo)
        self.assertNotEqual(exemplo.condominio.slug, self.cond.slug)
        imagens = list(Foto.objects.values_list("arquivo", flat=True))
        for url in [exemplo.url, exemplo.condominio.url]:
            resp = self.client.get(url)
            self.assertContains(resp, "noindex")
            self.assertNotContains(resp, "wa.me/")
            self.assertNotContains(resp, "RealEstateListing")
            self.assertNotContains(self.client.get("/sitemap.xml"), url)
        self.assertContains(self.client.get("/sitemap.xml"), self.real.url)
        self.assertContains(self.client.get(self.real.url), "wa.me/")
        self.assertNotContains(self.client.get(self.real.url), "noindex")
        self.assertContains(self.client.get("/"), "demo-tag")
        self.assertContains(self.client.get("/imoveis/"), "noindex")
        self.assertNotContains(self.client.get("/painel/imoveis/"), exemplo.titulo)
        self.assertEqual(self.client.get("/api/imoveis/contagem/").json()["total"], 18)
        self.assertEqual(
            Client()
            .post("/api/visita/", {"id": exemplo.ofertas.first().pk})
            .status_code,
            404,
        )
        self.mudar("ocultar")
        self.assertEqual(self.estado_real(), original)
        self.assertEqual(len(catalogo()[0]), 2)
        self.assertEqual(self.client.get(exemplo.url).status_code, 404)
        self.assertEqual(self.client.get(exemplo.condominio.url).status_code, 404)
        self.assertNotContains(self.client.get("/"), "demo-tag")
        self.assertNotContains(self.client.get("/imoveis/"), "demo-agrioes")
        self.assertEqual(self.client.get("/api/imoveis/contagem/").json()["total"], 2)
        self.assertEqual(
            self.client.post(
                "/api/lista/",
                [[exemplo.codigo, "venda"], [self.real.codigo, "venda"]],
                content_type="application/json",
            ).json()["ids"],
            [self.real.codigo],
        )
        for acao in ["ocultar", "ativar", "ativar"]:
            self.mudar(acao)
        self.assertEqual(list(Foto.objects.values_list("arquivo", flat=True)), imagens)
        self.assertEqual(Imovel.objects.count(), 18)
        self.assertEqual(self.estado_real(), original)

    def test_protegido(self):
        self.assertEqual(self.client.get(self.endpoint).status_code, 405)
        self.assertEqual(
            self.client.post(self.endpoint, {"acao": "x"}).status_code, 400
        )
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.admin)
        self.assertEqual(c.post(self.endpoint, {"acao": "ativar"}).status_code, 403)
        self.client.force_login(
            get_user_model().objects.create_user("visitante", is_staff=True)
        )
        self.assertEqual(
            self.client.post(self.endpoint, {"acao": "ativar"}).status_code, 302
        )
        self.assertFalse(ExibicaoDemo.habilitada())

    def test_falha_na_importacao(self):
        original = self.estado_real()
        with self.assertLogs("portal.painel", level="ERROR"), patch(
            "portal.demo.foto", side_effect=OSError("sem arquivo")
        ):
            self.mudar("ativar")
        self.assertEqual(self.estado_real(), original)
        self.assertFalse(ExibicaoDemo.habilitada())
        self.assertFalse(Bairro.objects.filter(demo=True).exists())
