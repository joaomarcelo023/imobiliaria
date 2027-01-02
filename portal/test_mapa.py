import os, math, json, tempfile, secrets
from pathlib import Path
from unittest import skipUnless
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import TestCase, Client, override_settings
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.core.exceptions import ValidationError
from .models import Imovel, Condominio, Oferta, Tipo, Bairro, Referencia, Mapa
from .geo import distancia
from .mapa import projetar
from .catalogo import catalogo
from time import perf_counter

P = "/api/mapa/pontos/"
C = "/api/mapa/cards/"
R = "/api/mapa/referencias/"


@override_settings(DEMO=True)
class MapaTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        bairro = Bairro.objects.create(nome="Alto", slug="alto")
        ref = Referencia.objects.create(
            nome="Praça Árvore",
            slug="arvore",
            bairro=bairro,
            categoria="bairro",
            ativa=True,
            lat=-22.4167,
            lng=-42.9667,
            fonte="Teste",
            aliases="Jardim",
        )
        t = Tipo.objects.create(nome="Apartamento", slug="apartamento")
        dados = dict(
            bairro=bairro,
            mostrar="completo",
            endereco_autorizado="Endereço liberado",
            capa="demo.jpeg",
            situacao="publicado",
            descricao="Simulação",
        )
        c = Condominio.objects.create(
            **dados,
            codigo="CD",
            slug="cd",
            titulo="Conjunto",
            precisao="exata",
            lat_publica=-22.4121135,
            lng_publica=-42.9667,
            exibir_no_mapa=True,
        )
        c.confirmar(None)
        c.save()
        for k, d in zip("ABCDEFGH", [100, 480, 510, 510, 0, 50, 200, None]):
            o = Imovel(
                codigo=k,
                titulo="Imóvel " + k,
                slug=k.lower(),
                tipo=t,
                notas_geo="Chave interna",
                **dados,
            )
            if k == "G":
                o.situacao = "suspenso"
            if k == "F":
                o.lat_real = -22.41625
                o.lng_real = -42.9667
            if k not in "FH":
                o.exibir_no_mapa = True
                o.precisao = "exata"
                if k in "CD":
                    o.condominio = c
                    o.origem = "predio"
                elif k == "E":
                    o.origem = "bairro"
                    o.referencia = ref
                    o.precisao = "regional"
                else:
                    o.lat_publica = round(-22.4167 + math.degrees(d / 6371000), 7)
                    o.lng_publica = -42.9667
                    if k == "B":
                        o.precisao = "aproximada"
                        o.lat_real = -22.4032102
                        o.lng_real = -42.9667
                        o.mostrar = "bairro"
                o.confirmar(None)
            o.save()
            Oferta.objects.create(imovel=o, modalidade="venda", preco=800000)
            if k == "A":
                Oferta.objects.create(imovel=o, modalidade="aluguel", preco=2300)

    def ids(self, p=""):
        return {o["id"] for o in self.client.get(P + "?" + p).json()["pontos"]}

    def test_raios(self):
        dados = self.client.get(P + "?area=-22.5,-43,-22.3,-42.8").json()
        self.assertEqual(
            [dados[k] for k in ["total_catalogo", "total_mapeavel", "total_na_area"]],
            [7, 5, 5],
        )
        self.assertEqual(self.ids(), set("ABCDE"))
        for r, ids in [(250, "A"), (500, "AB"), (1000, "ABCD")]:
            self.assertEqual(self.ids(f"referencia=arvore&raio={r}"), set(ids))
        self.assertEqual(self.ids("negociacao=aluguel"), {"A"})
        self.assertFalse(self.ids("negociacao=venda&preco_max=400000"))
        pontos = {o["id"]: o for o in dados["pontos"]}
        self.assertEqual(pontos["A"]["ofertas"], {"venda": 80000000, "aluguel": 230000})
        self.assertEqual(pontos["C"]["lat"], pontos["D"]["lat"])
        self.assertNotIn("distancia", pontos["E"])
        self.assertNotIn("Chave interna", str(dados))
        self.assertNotIn("22.4032102", str(dados))
        self.assertEqual(self.ids("area=-22.416,-43,-22.412,-42.8"), set("ABCD"))

    def test_privacidade(self):
        url = P + "?referencia=arvore&raio=500"
        a = self.client.get(url)
        Imovel.objects.filter(codigo="B").update(lat_real=-22.4045678)
        self.assertEqual(a.content, self.client.get(url).content)
        self.assertIn("no-store", a["Cache-Control"])
        self.assertNotIn("lat_real", self.client.get("/mapa/").content.decode())
        self.assertEqual(self.client.get("/painel/mapa/").status_code, 302)
        Condominio.objects.update(exibir_no_mapa=False)
        self.assertEqual(self.ids(), set("ABE"))
        Imovel.objects.filter(codigo="A").update(mostrar="bairro")
        cards = self.client.post(
            C, data='["B","A","F","C","H","G"]', content_type="application/json"
        ).json()
        self.assertEqual([o["id"] for o in cards["pontos"]], ["B"])
        self.assertNotIn("22.4045678", str(cards))
        self.assertEqual(Client(enforce_csrf_checks=True).post(C).status_code, 403)

    def test_referencias(self):
        for q in ["praça", "PRACA", "jardim"]:
            self.assertEqual(self.client.get(R, {"q": q}).json()[0]["slug"], "arvore")
        Referencia.objects.update(ativa=False)
        self.assertFalse(self.client.get(R).json())
        self.assertNotIn("E", self.ids())

    def test_regra(self):
        o = Imovel.objects.get(codigo="B")
        o.lat_publica = o.lat_real
        self.assertRaises(ValidationError, o.conferir)
        o.precisao = "exata"
        self.assertRaises(ValidationError, o.conferir)
        o = Imovel.objects.get(codigo="A")
        o.lat_publica = -22.41
        o.save()
        self.assertIsNone(o.ponto())
        self.assertRaises(ValidationError, Mapa(raio=500, raios="2000").clean)
        for q in [
            "area=nan,1,2,3",
            "area=2,1,1,3",
            "area=-80,-150,70,120",
            "zoom=30",
            "raio=27",
            "cursor=-1",
            "sql=abc",
            "referencia=inativa",
        ]:
            self.assertEqual(self.client.get(P + "?" + q).status_code, 400)
        self.assertEqual(
            self.client.post(
                C, json.dumps(["A"] * 25), content_type="application/json"
            ).status_code,
            400,
        )

    def test_distancia(self):
        a = (-22, -42)
        for n in [0, 249.9999, 250, 250.0001, 500, 1000]:
            b = (-22 + math.degrees(n / 6371000), -42)
            self.assertAlmostEqual(distancia(a, b), n, places=6)
            self.assertAlmostEqual(distancia(a, b), distancia(b, a), places=7)
        for b in [(None, 1), (0, 0), (0, float("inf"))]:
            self.assertRaises(ValueError, distancia, a, b)

    def test_medidas(self):
        for path in [P, "/api/imoveis/contagem/", C]:
            with CaptureQueriesContext(connection) as q:
                t = perf_counter()
                resp = (
                    self.client.get(path)
                    if path != C
                    else self.client.post(
                        C, '["A","B","C","D","E"]', content_type="application/json"
                    )
                )
                ms = (perf_counter() - t) * 1000
            print("Mapa", path, len(q), len(resp.content), round(ms, 2))
            self.assertLess(len(q), 22)


TILE = '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><rect width="256" height="256" fill="#e2eae1"/><path d="M0 0L256 256M0 256L256 0M0 128H256M128 0V256" stroke="white" stroke-width="4"/><text x="5" y="20" fill="#829888" font-size="10">BASE DE TESTE</text></svg>'


@skipUnless(os.getenv("TESTAR_PAINEL"), "Requer Chrome e Playwright")
@override_settings(DEMO=True)
class Experiencia(StaticLiveServerTestCase):
    def test_mapa(self):
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as tmp, override_settings(
            MEDIA_ROOT=Path(tmp)
        ):
            call_command("seed_demo")
            call_command("mapa_demo")
            call_command("mapa_demo")
            secret = secrets.token_urlsafe(24)
            get_user_model().objects.create_superuser("gestora", password=secret)
            predio_id=Condominio.objects.first().pk
            obj = Imovel.objects.get(codigo="0002")
            pw = self.enterContext(sync_playwright())
            browser = pw.chromium.launch(channel="chrome")
            t = browser.new_page(viewport=dict(width=1350, height=920), has_touch=True)
            t.set_default_timeout(4800)
            errors = []
            urls = []
            tiles = []
            t.on("pageerror", lambda e: (errors.append(str(e)), print(str(e))))
            t.on("request", lambda r: urls.append(r.url + " " + (r.post_data or "")))
            t.on(
                "response",
                lambda r: print(r.status, r.url) if r.status >= 400 else None,
            )

            def tile(r):
                tiles.append(r.request.headers.get("referer", ""))
                r.fulfill(content_type="image/svg+xml", body=TILE)

            t.route("https://tile.openstreetmap.org/**", tile)
            t.add_init_script(
                """window.calls=0;Object.defineProperty(navigator,'geolocation',{value:{getCurrentPosition(ok,no,options){calls++;window.done=()=>ok({coords:{latitude:-22.4167123,longitude:-42.9667456,accuracy:32}});window.fail=code=>no({code})}}})"""
            )
            js = t.evaluate

            def abrir(path):
                t.goto(self.live_server_url + path)

            def shot(s):
                if os.getenv("CAPTURAR"):
                    t.wait_for_timeout(350)
                    t.screenshot(path="docs/capturas/mapa-" + s + ".jpg", quality=80)

            abrir("/")
            t.locator("#geografia").scroll_into_view_if_needed()
            t.wait_for_selector(".geo-pino")
            self.assertEqual(js("calls"), 0)
            self.assertEqual(t.locator("#geografia .leaflet-container").count(), 1)
            shot("home")
            t.click(".gps")
            js("done()")
            t.wait_for_selector(".geo-cards article")
            self.assertLessEqual(t.locator(".geo-scroll article").count(), 4)
            shot("perto")
            abrir("/mapa/")
            t.wait_for_selector(".geo-scroll article")
            self.assertEqual(js("calls"), 0)
            for w in [1350, 1440, 1024, 768, 390, 360]:
                t.set_viewport_size(dict(width=w, height=920))
                t.wait_for_timeout(400)
                self.assertTrue(
                    js("document.documentElement.scrollWidth<=innerWidth"), w
                )
                self.assertTrue(t.locator(".leaflet-control-attribution").is_visible())
                shot(str(w))
            t.tap("#expandir")
            shot("expandido")
            t.tap("#expandir")
            t.set_viewport_size(dict(width=1350, height=920))
            t.click(".gps")
            js("fail(1)")
            shot("negado")
            self.assertIn("negada", t.inner_text("#aviso-mapa"))
            t.click(".gps")
            js("fail(3)")
            self.assertIn("esgotado", t.inner_text("#aviso-mapa"))
            t.click(".gps")
            t.click("#limpar-geo")
            js("done()")
            self.assertFalse(t.is_visible("#limpar-geo"))
            t.click(".gps")
            t.fill("#lugar", "praca")
            t.click("#lugar-lista button")
            js("done()")
            self.assertIn("referencia=praca-demo", t.url)
            t.wait_for_selector(".geo-scroll article")
            shot("referencia")
            self.assertGreater(
                js(
                    "document.querySelector('.leaflet-overlay-pane svg').getBoundingClientRect().width"
                ),
                100,
            )
            t.click(".gps")
            js("done()")
            t.locator("#raios button").first.click()
            t.wait_for_selector(".geo-scroll article")
            self.assertNotIn("referencia", t.url)
            self.assertEqual(js("calls"), 5)
            js("document.querySelector('.geo-pino').click()")
            t.wait_for_selector("#geo-previa article")
            shot("individual")
            t.click("#geo-previa [data-fav] >> nth=0")
            self.assertEqual(t.inner_text("#count"), "1")
            t.keyboard.press("Escape")
            t.click(".geo-scroll .localizar >> nth=0")
            t.wait_for_timeout(400)
            shot("ativo")
            t.click('.geo-scroll [data-code="0001"] .localizar')
            t.wait_for_timeout(300)
            self.assertEqual(t.locator('.geo-scroll article').count(),4)
            t.locator('.geo-pino .grupo').filter(has_text='2 imóveis').first.click()
            t.wait_for_selector('#geo-previa article')
            self.assertEqual(set(t.locator("#geo-previa article").evaluate_all("nodes=>nodes.map(e=>e.dataset.code)")),{"0001","0004"})
            shot("grupo")
            t.keyboard.press("Escape")
            t.click('[aria-label="Filtros do mapa"]')
            shot("filtro")
            t.select_option("#filter select[name=negociacao]", "venda")
            t.click("#filter [type=submit]")
            t.wait_for_selector(".geo-scroll article")
            self.assertIn("negociacao=venda", t.url)
            self.assertIn("Minha posição", t.inner_text("#explica"))
            self.assertTrue(
                all("22.4167123" not in u and "42.9667456" not in u for u in urls)
            )
            self.assertNotIn(
                "22.4167123",
                js(
                    "JSON.stringify([localStorage,sessionStorage,history.state,location.href])"
                ),
            )
            self.assertTrue(
                tiles and all(x == self.live_server_url + "/" for x in tiles), tiles[:2]
            )
            t.click("#limpar-geo")
            t.uncheck("#auto-area")
            t.click(".leaflet-control-zoom-in")
            t.wait_for_selector("#aplicar-area")
            t.click("#aplicar-area")
            t.click("#so-lista")
            self.assertFalse(t.locator(".visual").is_visible())
            t.click("#so-lista")
            abrir("/admin/login/")
            t.fill("#id_username", "gestora")
            t.fill("#id_password", secret)
            t.press("#id_password", "Enter")
            t.wait_for_url("**/admin/")
            abrir("/admin/portal/imovel/" + str(obj.pk) + "/change/")
            self.assertFalse(t.locator(".leaflet-container").count())
            t.click("#abrir-geo")
            t.locator(".cartografia").scroll_into_view_if_needed()
            t.click(".cartografia", position={"x": 200, "y": 140})
            x = t.input_value("#id_lat_publica")
            t.locator(".cartografia").press("Alt+ArrowUp")
            self.assertNotEqual(t.input_value("#id_lat_publica"), x)
            t.click("#prever")
            self.assertEqual(t.locator(".pino-real").count(), 0)
            shot("admin")
            t.click("#cancelar-geo")
            t.fill("#id_lat_publica", "-22,4148000")
            t.click("input[name=_continue]")
            self.assertIn("Revise e confirme", t.inner_text("body"))
            t.check("#id_confirmar_mapa")
            t.click("input[name=_continue]")
            if t.locator(".errorlist").count():
                print(t.locator(".errorlist").all_inner_texts())
            self.assertFalse(t.locator(".errorlist").count())
            self.assertIn("4148", t.input_value("#id_lat_publica"))
            abrir(f"/admin/portal/condominio/{predio_id}/change/")
            t.wait_for_selector("#abrir-geo")
            abrir("/admin/portal/referencia/add/")
            t.wait_for_selector("#abrir-geo")
            abrir("/painel/mapa/")
            t.click("#abrir-geo")
            t.wait_for_selector(".leaflet-container")
            t.route("https://tile.openstreetmap.org/**", lambda r: r.abort())
            abrir("/mapa/")
            t.wait_for_selector(".sem-base .geo-scroll article")
            self.assertIn("indisponível", t.inner_text("#aviso-mapa"))
            t.route("**/api/mapa/pontos/**", lambda r: r.abort())
            abrir("/mapa/")
            t.wait_for_selector("#geo-total button")
            self.assertTrue(t.locator(".catalogo-geo").is_visible())
            nojs = browser.new_page(java_script_enabled=False)
            nojs.goto(self.live_server_url + "/mapa/?tipo=casa")
            self.assertEqual(
                nojs.locator(".catalogo-geo").get_attribute("href"),
                "/imoveis/?tipo=casa",
            )
            nojs.close()
            self.assertFalse(errors)
            browser.close()
