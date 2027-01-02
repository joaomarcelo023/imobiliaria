"""Área de trabalho do administrador do portal."""

from functools import wraps
import re
from django import forms
from django.contrib import messages
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils.text import slugify
from django.views.decorators.cache import never_cache
from django.conf import settings
from .catalogo import catalogo
from django.views.decorators.http import require_POST
from django.db import DatabaseError
from django.core.exceptions import ValidationError
from .demo import definir_demo
from .models import ExibicaoDemo
import logging
from .models import (
    Imovel,
    Condominio,
    Bairro,
    Story,
    Colecao,
    Configuracao,
    Foto,
    Oferta,
    Caracteristica,
    MOD,
)

MENU = [
    (
        "Visão geral",
        [
            ("inicio", "Visão geral", "grid"),
            ("imoveis", "Imóveis", "house"),
            ("condominios", "Condomínios", "building"),
            ("bairros", "Bairros", "pin"),
        ],
    ),
    (
        "Site",
        [
            ("visual", "Aparência", "palette"),
            ("stories", "Stories", "layers"),
            ("colecoes", "Coleções", "image"),
            ("contato", "Atendimento", "chat"),
        ],
    ),
]
TITULOS = {k: t for g, items in MENU for k, t, i in items}
MODELOS = {
    "imoveis": (Imovel, "imóvel"),
    "condominios": (Condominio, "condomínio"),
    "bairros": (Bairro, "bairro"),
    "stories": (Story, "story"),
    "colecoes": (Colecao, "coleção"),
}
LOCAL = "bairro condominio rua interno mostrar endereco_autorizado"
GRUPOS = {
    "imoveis": [
        ("Dados básicos", "codigo tipo titulo descricao"),
        ("Localização", LOCAL),
        (
            "Detalhes",
            "quartos suites banheiros vagas andar conservacao privativa construida total terreno iptu frente topografia atributos ausentes",
        ),
        ("Valores", ""),
        ("Fotos", "capa alt foco"),
        ("Divulgação", "destaque investir similar slug seo resumo"),
    ],
    "condominios": [
        ("Dados básicos", "codigo titulo entrega descricao atributos ausentes"),
        ("Localização", LOCAL.replace("condominio ", "")),
        ("Fotos", "capa alt foco"),
        ("Divulgação", "destaque slug seo resumo"),
    ],
    "bairros": [("Localidade", "nome cidade uf sinonimos slug")],
    "stories": [
        ("Conteúdo", "imovel modalidade titulo imagem foco"),
        ("Exibição", "ativo ordem inicio fim"),
    ],
    "colecoes": [
        ("Apresentação", "nome capa texto"),
        ("Curadoria", "destacar excluir"),
    ],
    "visual": [
        ("Identidade", "marca paleta cantos logo simbolo rodape"),
        ("Página inicial", "cidade uf titulo stories chamada descricao mapa"),
        ("Captação", "captacao banner celular"),
        ("Compartilhamento", "social reserva"),
    ],
    "contato": [
        ("Dados comerciais", "whatsapp email creci horario endereco"),
        ("Mensagens", "compra locacao visita vender alugar"),
        ("Privacidade", "privacidade verificacao"),
    ],
}
ROTULOS = dict(
    codigo="Código",
    titulo="Título",
    descricao="Descrição",
    condominio="Condomínio",
    interno="Número e complemento privados",
    mostrar="Exibir no site",
    rua="Rua sem número",
    endereco_autorizado="Endereço autorizado",
    suites="Suítes",
    conservacao="Conservação",
    privativa="Área privativa (m²)",
    construida="Área construída (m²)",
    total="Área total (m²)",
    terreno="Terreno (m²)",
    iptu="Área no IPTU (m²)",
    frente="Frente (m)",
    atributos="Características",
    alt="Texto alternativo",
    foco="Foco horizontal (%)",
    destaque="Destacar no catálogo",
    investir="Mostrar em Para investir",
    similar="Usar na prévia de similares",
    slug="Final do endereço da página",
    seo="Título no Google",
    resumo="Descrição para busca",
    uf="UF",
    sinonimos="Sinônimos",
    imovel="Imóvel",
    inicio="Início",
    fim="Término",
    simbolo="Ícone do navegador",
    rodape="Logo do rodapé",
    paleta="Cor principal",
    cantos="Cantos dos cartões",
    logo="Logo do cabeçalho",
    stories="Chamada dos stories",
    chamada="Título da busca ilustrativa",
    mapa="Mapa ilustrativo",
    captacao="Texto para proprietários",
    banner="Banner para computador",
    celular="Banner para celular",
    social="Imagem de compartilhamento",
    reserva="Imagem de reserva",
    whatsapp="WhatsApp",
    email="E-mail",
    creci="CRECI",
    horario="Horário",
    endereco="Endereço comercial",
    locacao="Locação",
    visita="Visita",
    verificacao="Código do Search Console",
    preco="Preço (R$)",
    situacao="Situação",
    observacao="Observação pública",
    credito="Crédito",
    ativa="Visível",
)
DICAS = dict(
    codigo="Use um código único, como 0025. Ele fica fixo depois de salvar.",
    slug="Deixe vazio para gerar pelo título.",
    interno="Esta informação não aparece na ficha pública.",
    foco="0 à esquerda, 50 no centro e 100 à direita.",
    whatsapp="Apenas dígitos, incluindo 55 e DDD.",
    logo="PNG transparente • 660 × 160",
    simbolo="Quadrado • 160 × 160",
    rodape="660 × 160",
    mapa="1200 × 260",
    banner="1280 × 960",
    celular="800 × 500",
    social="1200 × 630",
    reserva="1200 × 630",
    capa="JPEG, PNG ou WebP • até 12 MB",
    imagem="Opcional. Sem imagem, o story usa a capa do imóvel.",
    destacar="A ordem de destaque respeita os critérios da coleção.",
    preco="Exemplo: 685000,00",
)


class Entrada(AdminAuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_superuser:
            raise forms.ValidationError("Use a conta de administrador do portal.")


class Login(LoginView):
    template_name = "painel/login.html"
    authentication_form = Entrada
    next_page = "/painel/"

    def get_context_data(self, **kw):
        return super().get_context_data(cfg=Configuracao.objects.first(), **kw)


def restrito(view):
    @never_cache
    @wraps(view)
    def dentro(request, *args, **kwargs):
        if not (
            request.user.is_active
            and request.user.is_staff
            and request.user.is_superuser
        ):
            return redirect("/painel/entrar/?next=" + request.path)
        return view(request, *args, **kwargs)

    return dentro


def tela(request, aba, arquivo, **ctx):
    return render(
        request,
        "painel/" + arquivo + ".html",
        dict(
            menu=MENU,
            aba=aba,
            titulo=TITULOS[aba],
            cfg=Configuracao.objects.first(),
            demo=ExibicaoDemo.habilitada(),
            **ctx,
        ),
    )


@restrito
@require_POST
def demonstracao(request):
    acao = request.POST.get("acao")
    if acao not in ("ativar", "ocultar"):
        from django.http import HttpResponseBadRequest

        return HttpResponseBadRequest("Ação inválida.")
    try:
        definir_demo(acao == "ativar")
    except (OSError, DatabaseError, ValidationError, ValueError, KeyError):
        logging.getLogger(__name__).exception("Falha na configuração de demonstração")
        messages.error(
            request,
            "Não foi possível alterar a demonstração. Confira o espaço em disco, as migrações e os arquivos em seed_assets.",
        )
    else:
        messages.success(
            request,
            (
                "Demonstração ativada. Os exemplos estão visíveis no site."
                if acao == "ativar"
                else "Demonstração desativada. Apenas anúncios reais aparecem no site."
            ),
        )
    return redirect("/painel/visual/")


def imoveis():
    return (
        Imovel.objects.filter(**({} if settings.DEMO else {"demo": False}))
        .select_related("bairro", "tipo")
        .prefetch_related("ofertas")
        .order_by("-atualizacao", "-pk")
    )


@restrito
def inicio(request):
    itens, _ = catalogo(settings.DEMO and ExibicaoDemo.habilitada())
    stats = [
        ("house", "Imóveis no site", len(itens), "publico"),
        ("tag", "À venda", sum("venda" in o.disponiveis for o in itens), "venda"),
        (
            "key",
            "Para alugar",
            sum("aluguel" in o.disponiveis for o in itens),
            "aluguel",
        ),
        (
            "edit",
            "Rascunhos",
            imoveis().filter(situacao="rascunho").count(),
            "rascunho",
        ),
    ]
    return tela(request, "inicio", "inicio", stats=stats, rows=imoveis()[:6])


@restrito
def lista(request, aba):
    model, nome = MODELOS[aba]
    q = request.GET.get("q", "").strip()
    filtro = request.GET.get("filtro", "")
    rows = model.objects.order_by("pk")
    if model == Imovel:
        rows = imoveis()
        if filtro in ("venda", "aluguel", "publico"):
            rows = rows.filter(
                pk__in=[
                    o.pk
                    for o in catalogo()[0]
                    if filtro == "publico" or filtro in o.disponiveis
                ]
            )
        elif filtro:
            rows = rows.filter(situacao=filtro)
    elif model == Condominio:
        rows = rows.select_related("bairro")
    elif model == Story:
        rows = model.objects.select_related("imovel")
    if not settings.DEMO:
        if model in (Condominio, Bairro):
            rows = rows.filter(demo=False)
        if model == Story:
            rows = rows.filter(imovel__demo=False)
    if q:
        if model in (Imovel, Condominio):
            rows = rows.filter(
                Q(titulo__icontains=q)
                | Q(codigo__icontains=q.lstrip("#"))
                | Q(bairro__nome__icontains=q)
            )
        elif model == Story:
            rows = rows.filter(
                Q(titulo__icontains=q)
                | Q(imovel__titulo__icontains=q)
                | Q(imovel__codigo__icontains=q)
            )
        else:
            rows = rows.filter(nome__icontains=q)
    return tela(
        request,
        aba,
        "lista",
        nome=nome,
        q=q,
        filtro=filtro,
        rows=Paginator(rows, 15).get_page(request.GET.get("page")),
        filtros=[
            ("publico", "No site"),
            ("venda", "À venda"),
            ("aluguel", "Para alugar"),
        ]
        + list(Imovel._meta.get_field("situacao").choices),
    )


class DecimalBrasileiro(forms.DecimalField):
    def to_python(self, value):
        if isinstance(value, str):
            value = value.strip().removeprefix("R$").strip()
            if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", value):
                value = value.replace(".", "")
        return super().to_python(value)


class Campos(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for k, f in list(self.fields.items()):
            if isinstance(f, forms.DecimalField):
                self.fields[k] = DecimalBrasileiro(
                    max_digits=f.max_digits,
                    decimal_places=f.decimal_places,
                    required=f.required,
                    label=f.label,
                    localize=True,
                )
        if "slug" in self.fields:
            self.fields["slug"].required = False
        for k, f in self.fields.items():
            f.label = ROTULOS.get(k, f.label)
            f.help_text = DICAS.get(k, "")
            if isinstance(f, forms.ImageField):
                f.widget = forms.FileInput(
                    attrs={"accept": "image/jpeg,image/webp,image/png"}
                )
            elif isinstance(f, forms.DecimalField):
                f.localize = True
                f.widget = forms.TextInput(
                    attrs={"inputmode": "decimal"},
                )
                f.widget.is_localized = True
            elif isinstance(f, forms.DateTimeField):
                f.widget = forms.DateTimeInput(
                    format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}
                )
            elif isinstance(f, forms.DateField):
                f.widget = forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
            elif isinstance(f, forms.ModelMultipleChoiceField):
                f.widget = forms.CheckboxSelectMultiple()
                if k in ("atributos", "ausentes"):
                    f.queryset = Caracteristica.objects.filter(
                        grupo=(
                            "privativa"
                            if isinstance(self.instance, Imovel)
                            else "condomínio"
                        )
                    )
                    f.label_from_instance = lambda x: x.nome
                else:
                    f.queryset = Imovel.objects.order_by("codigo")
                f.widget.choices = f.choices
            elif isinstance(f.widget, forms.Textarea) or k in (
                "compra",
                "locacao",
                "visita",
                "vender",
                "alugar",
                "captacao",
                "resumo",
            ):
                f.widget = forms.Textarea(attrs={"rows": 4})
            if (
                not settings.DEMO
                and isinstance(f, forms.ModelChoiceField)
                and f.queryset.model in (Bairro, Condominio, Imovel)
            ):
                f.queryset = f.queryset.filter(demo=False)
            if k == "codigo" and self.instance.pk:
                f.disabled = True
            if k == "paleta":
                f.widget = forms.RadioSelect(choices=f.choices)
            if k == "slug" and isinstance(self.instance, Bairro) and self.instance.pk:
                f.disabled = True
        if isinstance(self.instance, Oferta):
            for campo, nome in [
                ("condominio", "Condomínio"),
                ("iptu", "IPTU"),
                ("outros", "Outros"),
            ]:
                self.fields[campo + "_regra"].label = nome
                self.fields[campo].label = "Valor (R$)"
                self.fields[campo + "_anual"].label = "Valor anual"

    def clean(self):
        data = super().clean()
        if set(data.get("atributos", [])) & set(data.get("ausentes", [])):
            self.add_error(
                "ausentes", "Confira os itens marcados como presentes e ausentes."
            )
        if "slug" in self.fields and not data.get("slug"):
            data["slug"] = slugify(data.get("titulo") or data.get("nome") or "")[
                : self.fields["slug"].max_length
            ]
        if isinstance(self.instance, Bairro) and not data.get("slug"):
            self.add_error("slug", "Informe um identificador com letras ou números.")
        if (
            data.get("situacao") == "publicado"
            and data.get("tipo")
            and not data["tipo"].ativo
        ):
            self.add_error("tipo", "Escolha um tipo ativo.")
        return data


OfertaForm = forms.modelform_factory(
    Oferta,
    form=Campos,
    fields="preco situacao inicio fim condominio_regra condominio condominio_anual iptu_regra iptu iptu_anual outros_regra outros outros_anual observacao".split(),
)


def negociacoes(request, obj):
    atuais = {o.modalidade: o for o in obj.ofertas.all()} if obj.pk else {}
    for modo, nome in MOD:
        existe = modo in atuais
        ligado = (
            modo in request.POST
            if request.method == "POST"
            else existe and atuais[modo].situacao != "retirado"
        )
        instancia = atuais.get(modo) or Oferta(modalidade=modo, imovel=obj)
        form = OfertaForm(
            request.POST if ligado and request.method == "POST" else None,
            instance=instancia,
            prefix=modo,
        )
        yield dict(modo=modo, nome=nome, ligado=ligado, form=form, existe=existe)


@restrito
@transaction.atomic
def editar(request, aba, pk=None):
    config = aba in ("visual", "contato")
    model, nome = (Configuracao, "") if config else MODELOS[aba]
    obj = (
        (Configuracao.objects.first() or Configuracao(pk=1))
        if config
        else (get_object_or_404(model, pk=pk) if pk else model())
    )
    if not settings.DEMO and (
        getattr(obj, "demo", False) or (model == Story and pk and obj.imovel.demo)
    ):
        from django.http import Http404

        raise Http404
    lugar = model in (Imovel, Condominio)
    grupos = GRUPOS[aba]
    campos = [k for _, keys in grupos for k in keys.split()]
    if lugar:
        campos.append("situacao")
    Form = forms.modelform_factory(model, form=Campos, fields=campos)
    post = request.method == "POST"
    data = request.POST.copy() if post else None
    if post and lugar and request.POST.get("acao") in ("publicado", "rascunho"):
        data["situacao"] = request.POST["acao"]
    cfg = Configuracao.objects.first()
    initial = (
        {"cidade": cfg.cidade, "uf": cfg.uf}
        if cfg and model == Bairro and not pk
        else {}
    )
    if lugar and not pk and not post:
        ultimo = model.objects.filter(demo=False).count()
        while model.objects.filter(codigo=f"{ultimo+1:04d}").exists():
            ultimo += 1
        initial["codigo"] = f"{ultimo+1:04d}"
    form = Form(data, request.FILES if post else None, instance=obj, initial=initial)
    if aba == "visual":
        for k in ["marca", "cidade", "titulo"]:
            form.fields[k].required = True
        form.fields["titulo"].help_text = (
            "Use {cidade} para inserir a cidade automaticamente."
        )
    ofertas = list(negociacoes(request, obj)) if model == Imovel else []
    fotos = None
    if lugar:
        Galeria = forms.inlineformset_factory(
            model,
            Foto,
            form=Campos,
            fields=[
                "arquivo",
                "legenda",
                "alt",
                "ordem",
                "ativa",
                "foco",
                "credito",
                "ambientada",
            ],
            extra=0,
            can_delete=True,
        )
        fotos = Galeria(
            data, request.FILES if post else None, instance=obj, prefix="fotos"
        )
    if post:
        valido = form.is_valid()
        if fotos is not None and not fotos.is_valid():
            valido = False
        if lugar and pk and data.get("versao") != obj.atualizacao.isoformat():
            form.add_error(
                None,
                "Outra aba alterou esta ficha. Abra a versão mais recente antes de salvar.",
            )
            valido = False
        for oferta in ofertas:
            if oferta["ligado"] and not oferta["form"].is_valid():
                valido = False
        if (
            model == Imovel
            and data.get("situacao") == "publicado"
            and not any(
                o["ligado"] and o["form"].is_valid() and o["form"].instance.ativa
                for o in ofertas
            )
        ):
            form.add_error(
                None,
                "Em Valores, ative venda ou locação com preço positivo e disponibilidade vigente.",
            )
            valido = False
        if valido:
            obj = form.save()
            for oferta in ofertas:
                f = oferta["form"]
                if oferta["ligado"]:
                    f.instance.imovel = obj
                    f.save()
                elif oferta["existe"]:
                    f.instance.situacao = "retirado"
                    f.instance.save(update_fields=["situacao"])
            if fotos is not None:
                fotos.save()
            messages.success(
                request,
                (
                    "Alterações salvas."
                    if pk or config
                    else nome.capitalize() + " cadastrado com sucesso."
                ),
            )
            destino = request.path if config else f"/painel/{aba}/{obj.pk}/"
            if request.headers.get("X-Painel") == "arquivos":
                from django.http import JsonResponse

                return JsonResponse({"destino": destino})
            return redirect(destino)
    if post and request.headers.get("X-Painel") == "arquivos":
        from django.http import JsonResponse

        erros = []
        for current in (
            [form]
            + [a["form"] for a in ofertas if a["ligado"]]
            + (
                [f for f in fotos if not f.cleaned_data.get("DELETE")]
                if fotos is not None
                else []
            )
        ):
            for k, lista in current.errors.items():
                prefixo = current.prefix or ""
                campo = current.fields[k].label if k in current.fields else ""
                erros.append(
                    [
                        current.add_prefix(k),
                        " · ".join(filter(None, [prefixo, campo, " ".join(lista)])),
                    ]
                )
        if fotos is not None:
            erros.extend([["fotos", str(v)] for v in fotos.non_form_errors()])
        return JsonResponse({"erros": erros})
    secoes = [
        (nome_grupo, [form[k] for k in keys.split()]) for nome_grupo, keys in grupos
    ]
    return tela(
        request,
        aba,
        "editar",
        form=form,
        obj=obj,
        secoes=secoes,
        lugar=lugar,
        ofertas=ofertas,
        fotos=fotos,
        config=config,
        edicao=bool(pk),
        nome=nome,
        erro=post,
        amostra=imoveis().exclude(capa="")[:3] if aba == "visual" else [],
    )


urlpatterns = [
    path("", inicio),
    path("visual/demo/", demonstracao),
    path("entrar/", Login.as_view()),
    path("sair/", LogoutView.as_view(next_page="/painel/entrar/")),
]
for aba in MODELOS:
    urlpatterns.extend(
        [
            path(aba + "/", lista, {"aba": aba}),
            path(aba + "/<int:pk>/", editar, {"aba": aba}),
        ]
    )
    if aba != "colecoes":
        urlpatterns.append(path(aba + "/novo/", editar, {"aba": aba}))
for aba in ("visual", "contato"):
    urlpatterns.append(path(aba + "/", editar, {"aba": aba}))
