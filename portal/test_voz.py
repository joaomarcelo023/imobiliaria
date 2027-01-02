import os, tempfile, secrets
from pathlib import Path
from unittest import skipUnless
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings

MOCK = """
window.SpeechRecognition=undefined
window.mode='unavailable'
window.starts=[]
window.webkitSpeechRecognition=class{
 processLocally=false
 static async available(o){
  if(o.langs[0]!=='pt-BR'||!o.processLocally||mode==='error')throw Error()
  return mode
 }
 static async install(){if(window.broken)return false;mode='available';return true}
 start(){window.rec=this;starts.push(this.processLocally);this.onstart()}
 result(...args){this.onresult({results:args.map(t=>Object.assign([{transcript:t}],{isFinal:!window.partial}))})}
 stop(){this.onend()}
 abort(){this.aborted=true;this.onend()}
}
"""


@skipUnless(os.getenv("TESTAR_PAINEL"), "Requer Playwright e Chrome")
@override_settings(DEMO=True)
class Voz(StaticLiveServerTestCase):
    def test_navegador(self):
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as tmp, override_settings(
            MEDIA_ROOT=Path(tmp)
        ):
            call_command("seed_demo")
            pw_secret = secrets.token_urlsafe(24)
            get_user_model().objects.create_superuser("gestora", password=pw_secret)
            pw = self.enterContext(sync_playwright())
            browser = pw.chromium.launch(channel="chrome")
            print("Chrome", browser.version)
            t = browser.new_page(viewport=dict(width=1350, height=860), has_touch=True)
            t.set_default_timeout(4500)
            t.route(
                "https://tile.openstreetmap.org/**",
                lambda r: r.fulfill(
                    status=200,
                    content_type="image/svg+xml",
                    body='<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"/>',
                ),
            )
            erros = []
            requests = []
            t.on("pageerror", lambda e: erros.append(str(e)))
            t.on(
                "request",
                lambda req: (
                    requests.append((req.url, req.post_data))
                    if "/pesquisa/" in req.url
                    else None
                ),
            )
            t.add_init_script(MOCK)
            js = t.evaluate

            def click(text):
                t.get_by_role("button", name=text, exact=True).click()

            def snap(name):
                if os.getenv("CAPTURAR"):
                    t.wait_for_timeout(150)
                    t.screenshot(
                        path="docs/capturas/pesquisa-" + name + ".jpg", quality=82
                    )

            def mic():
                t.click("header .ditar")

            def cancelar():
                t.click("#cancelar")

            def state(s):
                self.assertEqual(t.get_attribute("#voz", "data-estado"), s)

            t.goto(self.live_server_url)
            for width in [360, 390, 768, 1024, 1350, 1440]:
                t.set_viewport_size(dict(width=width, height=830))
                self.assertTrue(
                    js("document.documentElement.scrollWidth<=innerWidth"), width
                )
                if width in (390, 1350):
                    snap(str(width))
            top = t.locator("#busca-topo")
            js("""window.realFetch=fetch; window.fetch=async(url,opts)=>{
     if(!url.includes('sugestoes'))return realFetch(url,opts)
     let q=opts.body.get('q')
     await new Promise(resolve=>setTimeout(resolve,q==='ca'?650:10))
     return new Response(JSON.stringify([{nome:q==='ca'?'Casa':'Apartamento',grupo:'Tipo'}]))
   };void 0""")
            top.fill("ca")
            t.wait_for_timeout(310)
            top.fill("ap")
            t.wait_for_timeout(710)
            self.assertIn("Apartamento", t.inner_text("#opcoes-topo"))
            t.locator("#opcoes-topo [role=option]").tap()
            self.assertEqual(top.input_value(), "Apartamento")
            js("window.fetch=realFetch;void 0")
            top.fill("casa em agr")
            t.wait_for_selector("#opcoes-topo [role=option]")
            snap("sugestoes")
            top.press("ArrowDown")
            top.press("Enter")
            self.assertEqual(top.input_value(), "casa em Agriões")
            js("document.querySelector('.pedido').scrollIntoView({block:'center'})")
            snap("inicio")
            t.click(".pedido .ditar")
            state("escolha")
            self.assertEqual(js("starts"), [])
            t.keyboard.press("Escape")
            self.assertEqual(top.input_value(), "casa em Agriões")
            js("mode='downloadable'")
            mic()
            cancelar()
            mic()
            js("window.broken=true")
            click("Instalar português")
            state("escolha")
            cancelar()
            js("mode='downloading'")
            mic()
            js("mode='downloadable';broken=false")
            click("Verificar novamente")
            click("Instalar português")
            state("pronto")
            click("Começar ditado")
            state("ouvindo")
            self.assertEqual(js("starts"), [True])
            js("rec.onerror({error:'not-allowed'});rec.onend()")
            state("falha")
            snap("permissao")
            cancelar()
            top.fill("casa")
            js("mode='error';document.querySelector('#voz').dataset.modo='local'")
            mic()
            state("falha")
            cancelar()
            self.assertEqual(js("starts"), [True])
            js("document.querySelector('#voz').dataset.modo='flexivel'")
            mic()
            snap("voz")
            click("Usar voz pelo navegador")
            js("rec.onend()")
            state("falha")
            cancelar()
            mic()
            click("Usar voz pelo navegador")
            js("window.partial=true;rec.result('no Alto');rec.onend()")
            state("revisao")
            self.assertEqual(t.input_value("#voz textarea"), "casa no Alto")
            cancelar()
            self.assertEqual(top.input_value(), "casa")
            js(
                "document.querySelector('header .ditar').click();document.querySelector('header .ditar').click()"
            )
            click("Usar voz pelo navegador")
            cancelar()
            js("rec.result('tarde');rec.onend()")
            self.assertTrue(js("rec.aborted && !document.querySelector('#voz').open"))
            requests.clear()
            t.click(".pedido .ditar")
            click("Usar voz pelo navegador")
            js(
                """rec.result('casa');rec.result('casa no');partial=false;rec.result('casa','no Alto')"""
            )
            click("Parar")
            state("revisao")
            self.assertEqual(t.input_value("#voz textarea"), "casa no Alto")
            snap("revisao")
            self.assertFalse(requests)
            t.click("#voz .btn")
            t.wait_for_url("**/imoveis/?*")
            self.assertEqual(len(requests), 1)
            self.assertIn("canal=voz", requests[0][1])
            url = t.url
            snap("lista")
            t.goto(self.live_server_url)
            js(
                "window.oldEngine=webkitSpeechRecognition;window.webkitSpeechRecognition=undefined"
            )
            mic()
            state("falha")
            cancelar()
            js("window.webkitSpeechRecognition=oldEngine;void 0")
            js('Object.defineProperty(window,"isSecureContext",{value:false})')
            mic()
            state("falha")
            cancelar()
            top.fill("comprar casa até 1 real")
            top.press("Enter")
            t.wait_for_url("**/imoveis/?*")
            snap("vazio")
            n = browser.new_page(java_script_enabled=False)
            n.goto(self.live_server_url)
            n.fill("#busca-topo", "casa no Alto")
            n.press("#busca-topo", "Enter")
            n.wait_for_url(url, timeout=5000)
            n.fill("#busca-topo", "casa até 800 mil")
            n.press("#busca-topo", "Enter")
            n.get_by_text("Você quer comprar ou alugar?").wait_for(timeout=4000)
            n.close()
            t.goto(self.live_server_url + "/painel/pesquisa/")
            t.fill("#id_username", "gestora")
            t.fill("#id_password", pw_secret)
            t.press("#id_password", "Enter")
            t.goto(self.live_server_url + "/painel/pesquisa/")
            t.fill("textarea", "comprar casa no Alto até 1 milhão")
            click("Simular")
            t.wait_for_selector("text=Diagnóstico")
            snap("simulador")
            self.assertFalse(erros)
            browser.close()
