import os, secrets, tempfile
from pathlib import Path
from unittest import skipUnless
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.management import call_command
from django.test import TestCase, override_settings
from .models import Imovel, Configuracao


class Acesso(TestCase):
    def test_permissoes(self):
        for url in ("/painel/", "/painel/visual/", "/painel/imoveis/novo/"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302)
            self.assertEqual(r["X-Robots-Tag"], "noindex")
        self.client.force_login(
            get_user_model().objects.create_user("visitante", is_staff=True)
        )
        self.assertEqual(
            self.client.post("/painel/visual/", {"marca": "X"}).status_code, 302
        )
        self.assertFalse(Configuracao.objects.exists())

    def test_publicacao_incompleta(self):
        self.client.force_login(get_user_model().objects.create_superuser("gestor"))
        data = dict(
            codigo="001",
            acao="publicado",
            foco="50",
            mostrar="bairro",
            **{"fotos-TOTAL_FORMS": 0, "fotos-INITIAL_FORMS": 0}
        )
        r = self.client.post("/painel/imoveis/novo/", data)
        self.assertContains(r, "Obrigatório para publicar")
        self.assertFalse(Imovel.objects.exists())
        data["acao"] = "rascunho"
        self.assertEqual(
            self.client.post("/painel/imoveis/novo/", data).status_code, 302
        )
        self.assertEqual(Imovel.objects.get().situacao, "rascunho")


@skipUnless(os.getenv("TESTAR_PAINEL"), "Requer Chrome e Playwright")
@override_settings(DEMO=True)
class Fluxo(StaticLiveServerTestCase):
    def test_painel(self):
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as tmp, override_settings(
            MEDIA_ROOT=Path(tmp)
        ):
            call_command("seed_demo")
            from .models import Colecao
            colecao_id=Colecao.objects.first().pk
            demo_id=Imovel.objects.get(codigo="0001").pk
            password = secrets.token_urlsafe(30)
            get_user_model().objects.create_superuser(
                username="administrador", password=password
            )
            with sync_playwright() as pw:
                b = pw.chromium.launch(channel="chrome")
                t = b.new_page(viewport=dict(width=1360, height=920))
                t.set_default_timeout(4000)
                t.route(
                    "https://tile.openstreetmap.org/**",
                    lambda r: r.fulfill(
                        status=200,
                        content_type="image/svg+xml",
                        body='<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"/>',
                    ),
                )
                erros = []
                t.on("pageerror", lambda err: erros.append(str(err)))
                t.on(
                    "response",
                    lambda r: (
                        erros.append((r.status, r.url)) if r.status >= 400 else None
                    ),
                )

                def abrir(url):
                    t.goto(self.live_server_url + "/painel/" + url)

                def captura(n):
                    t.wait_for_timeout(220)
                    t.screenshot(path="docs/capturas/painel-" + n + ".jpg", quality=88)

                def largura(w):
                    t.set_viewport_size(dict(width=w, height=920))
                    assert t.evaluate("document.body.scrollWidth<=innerWidth"), (
                        w,
                        t.url,
                    )

                def salvar(btn=".save .primary"):
                    with t.expect_navigation():
                        t.click(btn)
                    if t.locator(".alert").count():
                        print(t.locator(".alert,.errorlist").all_text_contents())
                    assert t.locator(".ok").count(), t.url

                abrir("")
                t.fill("#id_username", "administrador")
                t.fill("#id_password", password)
                t.click(".primary")
                t.wait_for_selector(".dash")
                captura("inicio")
                largura(390)
                captura("celular")
                t.click("#abrir")
                t.keyboard.press("Escape")
                largura(1360)
                for u in (
                    "imoveis/",
                    "condominios/",
                    "stories/",
                    "bairros/",
                    f"colecoes/{colecao_id}/",
                    "contato/",
                    f"imoveis/{demo_id}/",
                    "visual/",
                ):
                    abrir(u)
                    for w in [360, 768, 1024, 1360]:
                        largura(w)
                captura("visual")
                salvar("button[value=ocultar]")
                t.wait_for_selector("button[value=ativar]")
                t.goto(self.live_server_url + "/imoveis/")
                assert not t.locator("article").count()
                abrir("visual/")
                t.once("dialog", lambda d: d.accept())
                salvar("button[value=ativar]")
                t.wait_for_selector("button[value=ocultar]")
                t.goto(self.live_server_url + "/imoveis/")
                assert t.locator("article .selo").count() == 16
                abrir("visual/")
                t.check("input[value=oceano]")
                t.select_option("#id_cantos", "retos")
                t.set_input_files("#id_logo", "seed_assets/logo.png")
                t.click("text=Página inicial")
                t.fill("#id_titulo", "Moradias em {cidade}")
                salvar()
                t.goto(self.live_server_url + "/")
                assert "oceano" in t.get_attribute("body", "class")
                assert t.inner_text("h1") == "Moradias em Teresópolis"
                abrir("imoveis/novo/")
                t.fill("#id_codigo", "5555")
                t.fill("#id_titulo", "Casa da serra")
                t.select_option("#id_tipo", label="Casa")
                t.fill("#id_descricao", "Descrição pública")
                captura("cadastro")
                t.click('.tabs a:has-text("Localização")')
                t.select_option("#id_bairro", label="Alto")
                t.fill("#id_interno", "Segredo local")
                t.click('.tabs a:has-text("Valores")')
                for m, v in [("venda", "685.000,00"), ("aluguel", "2000,00")]:
                    t.check("input[name=" + m + "]")
                    t.fill("#id_" + m + "-preco", v)
                t.click('.tabs a:has-text("Fotos")')
                t.set_input_files("#id_capa", "seed_assets/2-0.jpg")
                t.set_input_files(
                    "#batch", ["seed_assets/2-1.jpg", "seed_assets/2-2.jpg"]
                )
                t.locator("[data-down]").first.click()
                # Um erro de preço deve preservar todos os arquivos locais.
                t.evaluate("document.querySelector('#id_venda-preco').value='-1'")
                t.click("button[value=publicado]")
                t.wait_for_selector(".alert")
                t.fill("#id_venda-preco", "685.000,00")
                assert t.locator("#id_capa").evaluate("i=>i.files.length") == 1
                salvar("button[value=publicado]")
                assert t.input_value("#id_situacao") == "publicado"
                t.click('.tabs a:has-text("Fotos")')
                assert t.locator(".foto").count() == 2
                captura("galeria")
                salvar()
                t.goto(self.live_server_url + "/imovel/5555/casa-da-serra/")
                html = t.inner_text("main")
                assert (
                    "685.000,00" in html
                    and "2.000,00" in html
                    and "Segredo local" not in html
                )
                abrir("bairros/novo/")
                t.fill("#id_nome", "Recanto das Flores")
                salvar()
                abrir("condominios/novo/")
                t.fill("#id_titulo", "Jardins da Serra")
                t.fill("#id_descricao", "Descrição")
                t.click('.tabs a:has-text("Localização")')
                t.select_option("#id_bairro", label="Recanto das Flores")
                t.click('.tabs a:has-text("Fotos")')
                t.set_input_files("#id_capa", "seed_assets/17-0.jpg")
                salvar("button[value=publicado]")
                abrir("stories/novo/")
                t.select_option("#id_imovel", label="5555 • Casa da serra")
                t.select_option("#id_modalidade", "venda")
                salvar()
                abrir(f"colecoes/{colecao_id}/")
                salvar()
                abrir("contato/")
                salvar()
                abrir(f"imoveis/{demo_id}/")
                salvar()
                t.click('form[action="/painel/sair/"] button')
                t.wait_for_selector("#id_username")
                assert not erros, erros
                b.close()
