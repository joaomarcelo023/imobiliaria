from .views import *
from django.test import TestCase, override_settings
from django.core.management import call_command
from django.contrib.auth import get_user_model
from django.test.utils import CaptureQueriesContext
from django.db import connection
from urllib.parse import parse_qs, urlsplit
from tempfile import TemporaryDirectory
from django.template.defaultfilters import slugify


@override_settings(DEMO=True)
class Portal(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.enterClassContext(override_settings(MEDIA_ROOT=cls.tmp.name))
        call_command("seed_demo")

    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser(username="editor")

    def setUp(self):
        self.o = Imovel.objects.get(codigo="0001")

    def test_carga(self):
        self.o.titulo = "Alterado"
        self.o.save()
        call_command("seed_demo")
        self.o.refresh_from_db()
        self.assertEqual(
            (
                self.o.titulo,
                Imovel.objects.count(),
                Foto.objects.count(),
                Story.objects.count(),
            ),
            ("Alterado", 16, 65, 16),
        )
        call_command("verificar")

    def test_home(self):
        h = self.client.get("/").content.decode()
        self.assertEqual(h.count('aria-disabled="true"'), 1)
        self.assertEqual(h.count('action="/pesquisa/interpretar/"'), 2)
        self.assertLess(h.index("É tipo stories"), h.index("Continue <"))
        self.assertNotIn("wa.me/", h)
        self.assertNotIn("corretor", h)

    def test_custos(self):
        a = self.o.ofertas.get(modalidade="aluguel")
        self.assertEqual(a.mensal, Decimal("2474.50"))
        self.assertEqual(
            self.o.ofertas.get(modalidade="venda").mensal, Decimal("474.50")
        )
        a.condominio_regra = "incluído"
        self.assertEqual(a.mensal, Decimal("2186.22"))
        a.iptu_regra = "desconhecido"
        self.assertTrue(a.incompleto)
        a.iptu_regra = "separado"
        a.iptu_anual = True
        a.iptu = Decimal("12.06")
        self.assertEqual(a.mensal, Decimal("2001.01"))

    def test_publicacao(self):
        self.o.capa = ""
        with self.assertRaises(ValidationError):
            self.o.full_clean()
        a = self.o.ofertas.first()
        a.preco = -2
        with self.assertRaises(ValidationError):
            a.full_clean()
        with self.assertRaises(ValidationError):
            validar(ContentFile(b"unsafe", name="teste.jpg"))

    def test_filtro(self):
        p = "negociacao=venda&tipo=apartamento&bairro=agrioes&quartos=2&preco_max=685000"
        self.assertEqual(
            self.client.get("/api/imoveis/contagem/?" + p).json()["total"], 1
        )
        self.assertContains(self.client.get("/imoveis/?" + p), self.o.url)
        itens, _ = catalogo()
        self.assertEqual(len(itens), 16)
        for q, n in [
            (
                "negociacao=aluguel&mensal=on&preco_max=2474.49&bairro=agrioes&quartos=2",
                0,
            ),
            ("tipo=loteterreno&area_min=840&quartos=4", 1),
            ("preco_max=5", 0),
            ("codigo=0001,0002&tipo=loja", 2),
        ]:
            self.assertEqual(buscar(itens, QueryDict(q))["total"], n)
        for q in ["quartos=4", "vagas=0", "atributo=c-elevador&atributo=mobiliado"]:
            self.assertTrue(buscar(itens, QueryDict(q))["total"])

    def test_colecoes(self):
        itens, _ = catalogo()
        self.assertEqual(Colecao.objects.count(), 7)
        for c in Colecao.objects.all():
            self.assertEqual(
                self.client.get("/selecao/" + c.slug + "/").status_code, 200
            )
            if c.slug != "em-alta":
                self.assertGreater(buscar(itens, QueryDict(), c.slug)["total"], 0)
        c = Colecao.objects.get(slug="piscina")
        c.excluir.add(self.o)
        self.assertNotIn(self.o, buscar(itens, QueryDict(), c.slug)["itens"])

    def test_ranking(self):
        for a in self.o.ofertas.all():
            for i in range(2):
                self.client.post("/api/visita/", {"id": a.pk})
        self.assertEqual(Visita.objects.count(), 2)
        self.assertEqual(buscar(catalogo()[0], QueryDict(), "em-alta")["total"], 1)
        Visita.objects.update(dia=timezone.localdate() - timedelta(days=7))
        self.assertEqual(buscar(catalogo()[0], QueryDict(), "em-alta")["total"], 0)

    def test_whats(self):
        c = Configuracao.objects.first()
        for msg in [c.compra, c.locacao, c.visita, c.vender, c.alugar]:
            u = urlsplit(
                whatsapp(
                    "5521000000000",
                    msg + " & +",
                    titulo="Ação",
                    url="https://example.org/?a=b",
                )
            )
            self.assertEqual(u.netloc, "wa.me")
            self.assertTrue(parse_qs(u.query)["text"][0].endswith(" & +"))
        self.assertFalse(whatsapp("", "x"))

    def test_privado(self):
        self.o.interno = "DADO INTERNO"
        self.o.titulo = "</script><script>alert(1)"
        self.o.save()
        r = self.client.get(self.o.url)
        self.assertNotContains(r, "DADO INTERNO")
        self.assertNotContains(r, self.o.titulo)
        self.assertContains(r, "noindex")
        self.assertNotContains(self.client.get("/sitemap.xml"), self.o.url)
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.assertEqual(self.client.get("/previa/0001/").status_code, 404)
        self.assertEqual(self.client.get("/imovel/0001/antigo/").status_code, 301)
        self.assertEqual(self.client.get("/robots.txt").status_code, 200)

    def test_retirar(self):
        self.o.ofertas.filter(modalidade="venda").update(situacao="retirado")
        self.assertNotContains(self.client.get(self.o.url), "685.000")
        self.o.condominio.situacao = "suspenso"
        self.o.condominio.save()
        self.assertNotContains(self.client.get(self.o.url), self.o.condominio.titulo)
        self.o.situacao = "arquivado"
        self.o.save()
        self.assertEqual(self.client.get(self.o.url).status_code, 404)
        self.assertEqual(
            self.client.post(
                "/api/lista/", [["0001", ""]], content_type="application/json"
            ).json()["ids"],
            [],
        )

    def test_admin(self):
        self.client.force_login(self.admin)
        for u in [
            "/admin/",
            "/admin/portal/imovel/add/",
            "/admin/portal/imovel/",
            "/admin/portal/imovel/1/change/",
            "/admin/portal/condominio/add/",
            "/previa/0001/",
        ]:
            self.assertEqual(self.client.get(u).status_code, 200)

    def test_producao(self):
        with override_settings(DEMO=False, INDEX=True):
            self.assertFalse(catalogo()[0])
            self.assertContains(self.client.get("/"), "noindex")

    def test_consultas(self):
        def medir():
            with CaptureQueriesContext(connection) as q:
                self.client.get("/imoveis/")
            return len(q)

        muitos = medir()
        Imovel.objects.exclude(pk=self.o.pk).update(situacao="suspenso")
        poucos = medir()
        print("Consultas para 1 e 16:", poucos, muitos)
        self.assertLessEqual(muitos, poucos + 1)

    def test_links_e_json(self):
        from html.parser import HTMLParser
        import re, json

        class Links(HTMLParser):
            def handle_starttag(self, tag, attrs):
                u = dict(attrs).get("href", "")
                if tag == "a" and u.startswith("/"):
                    urls.add(u.split("#")[0])

        urls = set()
        for pagina in ["/", "/imoveis/", "/condominios/", self.o.url]:
            html = self.client.get(pagina).content.decode()
            Links().feed(html)
            self.assertIn(
                "@graph",
                json.loads(
                    re.search(
                        r'<script type="application/ld\+json">(.*?)</script>', html
                    ).group(1)
                ),
            )
        for u in urls:
            if u.startswith("/media/"):
                self.assertTrue((Path(settings.MEDIA_ROOT) / u[7:]).is_file(), u)
            else:
                self.assertEqual(self.client.get(u).status_code, 200, u)
        print("Destinos internos:", len(urls))

    def test_alteracao_capa(self):
        from portal.management.commands.seed_demo import foto

        story = Story.objects.get(imovel=self.o)
        story.imagem = foto(1, 3)
        story.save()
        self.o.capa = foto(1, 2)
        self.o.save()
        self.assertContains(self.client.get("/"), story.imagem.url)
        self.assertContains(self.client.get("/imoveis/"), self.o.capa.url)
        cfg = Configuracao.objects.get()
        for nome in ["logo", "simbolo", "mapa", "banner", "rodape", "celular"]:
            setattr(cfg, nome, foto(1, 1))
        cfg.save()
        h = self.client.get("/")
        for nome in ["logo", "simbolo", "mapa", "banner", "rodape", "celular"]:
            self.assertContains(h, getattr(cfg, nome).url)

    def test_sitemap(self):
        Configuracao.objects.update(whatsapp="5521000000000")
        Imovel.objects.filter(pk=self.o.pk).update(demo=False)
        with override_settings(DEMO=False, INDEX=True, ORIGIN="https://example.org"):
            self.assertContains(
                self.client.get("/sitemap.xml"), "https://example.org" + self.o.url
            )
            Imovel.objects.update(situacao="suspenso")
            self.assertNotContains(self.client.get("/sitemap.xml"), self.o.url)
