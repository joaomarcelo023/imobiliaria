"""Executar com Chrome e Playwright no ambiente de teste."""

import os, tempfile, sys, subprocess, secrets, time
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.request import urlopen

os.environ.update(
    DJANGO_SETTINGS_MODULE="config.settings",
    DEMO="1",
    PRODUCAO="0",
    SECRET_KEY=secrets.token_urlsafe(48),
)
from django.conf import settings

assert not os.getenv("PGHOST")
import django

django.setup()
from django.core.management import call_command
from django.contrib.auth import get_user_model
from django.test import Client
from portal.models import *

root = Path("docs/capturas")
root.mkdir(exist_ok=True)
url = "http://127.0.0.1:8174"


def test(b):
    t = b.new_context().new_page()
    erros = []
    t.on(
        "console",
        lambda m: erros.append((m.text, m.location)) if m.type == "error" else None,
    )
    t.on("pageerror", lambda e: erros.append(str(e)))
    t.on(
        "response",
        lambda r: erros.append((r.status, r.url)) if r.status >= 400 else None,
    )
    t.set_default_timeout(4500)

    def goto(path):
        t.goto(url + path)
        t.wait_for_timeout(300)

    def foto(nome, full=False):
        t.wait_for_timeout(200)
        t.screenshot(path=str(root / (nome + ".jpg")), quality=85, full_page=full)

    def size(w):
        t.set_viewport_size(dict(width=w, height=890))
        t.wait_for_timeout(120)
        assert t.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            t.url,
            w,
        )

    def click(s):
        t.locator(s).first.click()

    goto("/")
    for w in [360, 390, 768, 1024, 1350, 1440]:
        size(w)
        foto("home-" + str(w))
    size(1350)
    t.evaluate("document.querySelectorAll('img').forEach(i=>i.loading='eager')")
    foto("inicio", True)
    click("[data-open=menu]")
    foto("menu")
    t.keyboard.press("Escape")
    t.mouse.move(850, 315)
    t.mouse.down()
    t.mouse.move(370, 315, steps=14)
    t.mouse.up()
    t.wait_for_timeout(400)
    assert t.url == url + "/" and t.locator(".stories .rail").evaluate(
        "e=>e.scrollLeft>0"
    )
    t.evaluate("document.querySelector('.stories .rail').scrollLeft=0")
    t.evaluate(
        'Object.defineProperty(navigator, "share", {value:async x=>window.sent=x.url})'
    )
    click(".stories [data-share]")
    t.wait_for_timeout(250)
    assert t.evaluate("window.sent").endswith("/selecao/stories/")
    click(".stories .next")
    t.wait_for_timeout(500)
    assert t.locator(".stories .rail").evaluate("e=>e.scrollLeft>0")
    click(".stories .prev")
    t.wait_for_timeout(500)
    click("[data-open=filtros]")
    t.wait_for_timeout(500)
    foto("filtros")
    t.select_option("[name=negociacao]", "venda")
    for v in ["apartamento", "agrioes"]:
        t.check("input[value=" + v + "]")
    t.check('[name=quartos][value="2"]')
    t.fill("[name=preco_max]", "685001")
    t.fill("[name=preco_max]", "685000")
    t.wait_for_selector("text=Ver 1 imóvel")
    click('summary:has-text("Ver mais")')
    t.locator("input[value=c-elevador]").scroll_into_view_if_needed()
    foto("avancados")
    click("#filter [type=submit]")
    t.wait_for_url("**/imoveis/?*")
    assert t.locator("article").count() == 1
    foto("resultado")
    goto("/imoveis/?codigo=9999")
    foto("vazio")
    goto("/imoveis/")
    for w in (360, 390, 768, 1024, 1350, 1440):
        size(w)
    foto("catalogo")
    goto("/imovel/0001/varanda-com-vista-para-a-serra/")
    for w in (360, 390, 768, 1024, 1350):
        size(w)
        if w in (390, 1350):
            foto("ficha-" + str(w), True)
    click("[data-fav]")
    click("#grade")
    foto("grade", True)
    click("#principal a")
    t.keyboard.press("ArrowRight")
    assert "2 / 12" in t.inner_text("#viewer p")
    foto("galeria")
    t.keyboard.press("Escape")
    click("[data-tab=comum]")
    click("#comum a")
    t.keyboard.press("Escape")
    click("aside a[href*=aluguel]")
    t.wait_for_selector("text=R$ 2.474,50")
    goto("/minha-lista/")
    t.wait_for_selector("#saved article")
    foto("lista")
    click("[data-list=favoritos]")
    t.wait_for_timeout(300)
    outra = t.context.new_page()
    outra.goto(url + "/minha-lista/#favoritos")
    outra.locator("#saved [data-fav]").first.click()
    t.wait_for_function("document.querySelector('#count').textContent==='0'")
    outra.close()
    goto("/imovel/0002/casa-com-piscina-e-deck/")
    goto("/imovel/0001/varanda-com-vista-para-a-serra/")
    goto("/minha-lista/")
    t.wait_for_selector("#saved article")
    assert t.locator("#saved article").evaluate_all(
        "els=>els.map(e=>e.dataset.code)"
    ) == ["0001", "0002"]
    t.once("dialog", lambda d: d.accept())
    click("#clear")
    t.wait_for_selector("#saved article", state="detached")
    goto("/condominio/residencial-cedros/")
    foto("condominio", True)
    t.evaluate(
        "document.querySelector('#principal img').dispatchEvent(new Event('error'))"
    )
    assert t.locator("#principal img").first.get_attribute("src") == t.locator(
        "body"
    ).get_attribute("data-reserva")
    touch = b.new_context(
        has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844}
    )
    mobile = touch.new_page()
    mobile.goto(url + "/")
    mobile.locator(".story").first.tap()
    mobile.wait_for_selector("#visit", state="attached", timeout=4500)
    mobile.locator("#principal a").first.tap()
    mobile.wait_for_selector("#viewer[open]")
    touch.close()
    # Sessão criada antes de iniciar o Chrome

    t.context.add_cookies(
        [dict(name="sessionid", value=cl.cookies["sessionid"].value, url=url)]
    )
    goto("/admin/portal/condominio/add/")
    t.fill("#id_codigo", "C90")
    t.fill("#id_titulo", "Conjunto de teste")

    t.fill("#id_descricao", "Exemplo")
    t.select_option("#id_situacao", "publicado")
    t.set_input_files("#id_capa", "seed_assets/17-0.jpg")

    def escolher(campo, nome):
        click("[aria-labelledby=select2-id_" + campo + "-container]")
        t.locator(".select2-search__field").last.fill(nome)
        t.locator(".select2-results__option").filter(has_text=nome).first.click()

    escolher("bairro", "Agriões")
    click("input[name=_save]")
    t.wait_for_selector(".success")
    goto("/admin/portal/imovel/add/")
    foto("cadastro", True)
    t.fill("#id_codigo", "0900")
    t.fill("#id_titulo", "Apartamento de teste")

    t.fill("#id_descricao", "Exemplo")
    t.select_option("#id_tipo", label="Apartamento")
    t.select_option("#id_situacao", "publicado")
    escolher("bairro", "Agriões")
    escolher("condominio", "Conjunto de teste")
    t.select_option("#id_ofertas-0-modalidade", "venda")
    t.fill("#id_ofertas-0-preco", "100000,25")
    click("input[name=_save]")
    t.wait_for_selector(".errorlist")
    t.set_input_files("#id_capa", "seed_assets/1-0.jpg")
    click("input[name=_save]")
    t.wait_for_selector(".success")
    goto("/condominios/")
    click('a:has-text("Conjunto de teste")')
    assert "Apartamento de teste" in t.locator("main").inner_text()
    goto("/admin/portal/imovel/1/change/")
    t.locator("#fotos-group").scroll_into_view_if_needed()
    foto("ordenacao")
    t.set_input_files(
        "#fotos-group input[multiple]", ["seed_assets/1-2.jpg", "seed_assets/1-3.jpg"]
    )
    assert t.locator("#fotos-group .inline-related:not(.empty-form)").count() == 13
    with t.expect_navigation(timeout=8500):
        click("input[name=_continue]")
    t.wait_for_load_state()
    if t.locator(".errorlist").count():
        print(t.locator(".errorlist").all_text_contents())
    assert (
        t.locator("#fotos-group .inline-related:not(.empty-form)").count() == 13
    ), t.url
    assert not erros, erros
    print("Navegação aprovada")


with tempfile.TemporaryDirectory() as tmp:
    os.environ["SERRA_TESTE"] = tmp
    settings.DATABASES["default"]["NAME"] = Path(tmp) / "test.sqlite3"
    settings.MEDIA_ROOT = Path(tmp) / "media"
    from django.db import connections

    connections["default"].settings_dict["NAME"] = settings.DATABASES["default"]["NAME"]
    call_command("migrate", verbosity=0)
    call_command("seed_demo")
    cl = Client()
    cl.force_login(get_user_model().objects.create_superuser(username="teste"))
    proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", "127.0.0.1:8174", "--noreload"],
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(30):
            try:
                urlopen(url)
                break
            except OSError:
                time.sleep(0.3)
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome")
            test(b)
            b.close()
    finally:
        proc.terminate()
        proc.wait()
        connections.close_all()
