from django.contrib import admin, messages
from django.http import QueryDict
from django.forms.models import BaseInlineFormSet, ModelForm
from django.utils.html import format_html
from .catalogo import *

admin.site.site_header = "Gestão imobiliária"
admin.site.index_title = "Administração"


class NomeAdmin(admin.ModelAdmin):
    search_fields = ["nome"]
    prepopulated_fields = {"slug": ["nome"]}

    def get_readonly_fields(self, r, obj=None):
        return ["slug"] if obj else []

    def get_prepopulated_fields(self, r, obj=None):
        return {} if obj else self.prepopulated_fields


admin.site.register([Tipo, Bairro, Caracteristica, Pagina], NomeAdmin)


@admin.register(Colecao)
class Colecoes(admin.ModelAdmin):
    readonly_fields = ["slug"]
    filter_horizontal = ["destacar", "excluir"]

    def has_delete_permission(self, *args):
        return False

    def has_add_permission(self, *args):
        return False


@admin.register(Configuracao)
class Painel(admin.ModelAdmin):
    def has_add_permission(self, r):
        return not Configuracao.objects.exists()

    def has_delete_permission(self, *a):
        return False


class Ofertas(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if self.instance.situacao == "publicado" and not any(
            f.cleaned_data and not f.cleaned_data.get("DELETE") and f.instance.ativa
            for f in self.forms
        ):
            raise ValidationError(
                "Inclua pelo menos uma oferta disponível e vigente ou salve como rascunho."
            )


class Negociacao(admin.StackedInline):
    model = Oferta
    formset = Ofertas
    extra = 1
    max_num = 2
    formfield_overrides = {m.DecimalField: {"localize": True}}


class Fotos(admin.StackedInline):
    model = Foto
    extra = 0
    fields = [
        "miniatura",
        "arquivo",
        "ambientada",
        ("ordem", "ativa", "foco"),
        ("alt", "legenda", "credito"),
    ]
    readonly_fields = ["miniatura"]

    def miniatura(self, x):
        return mini(x.arquivo)


def mini(f):
    return format_html('<img src="{}" width="90">', f.url) if f else "Sem foto"


from .admin_geo import CadastroGeo, FormGeo, FiltroMapa, CAMPO_GEO, Recursos


class DadosLugar(FormGeo):
    def clean(self):
        data = super().clean()
        if set(data.get("atributos", [])) & set(data.get("ausentes", [])):
            self.add_error("ausentes", "Há itens marcados como presentes e ausentes.")
        return data


class Cadastro(CadastroGeo, admin.ModelAdmin):
    form = DadosLugar

    def get_readonly_fields(self, r, obj=None):
        return list(self.readonly_fields) + (["codigo"] if obj else [])

    def get_prepopulated_fields(self, r, obj=None):
        return self.prepopulated_fields

    def response_change(self, r, obj):
        if "_visualizar" in r.POST:
            from django.shortcuts import redirect

            return redirect(
                "/previa/" + obj.codigo + "/" if self.model == Imovel else obj.url
            )
        return super().response_change(r, obj)

    def get_queryset(self, r):
        q = super().get_queryset(r).select_related("bairro")
        return (
            q.select_related("tipo").prefetch_related("ofertas")
            if self.model == Imovel
            else q
        )

    class Media(Recursos):
        js = [*Recursos.js, "fotos.js"]

    prepopulated_fields = {"slug": ["titulo"]}
    search_fields = ["codigo", "titulo", "rua"]
    autocomplete_fields = ["bairro"]
    filter_horizontal = ["atributos", "ausentes"]
    readonly_fields = [
        "publicado",
        "atualizacao",
        "aprovado_por",
        "aprovado_em",
        "editor_geo",
    ]
    list_filter = ["situacao", "bairro", FiltroMapa]
    actions = ["retirar_mapa", "suspender", "arquivar", "publicar", "destacar"]

    def formfield_for_manytomany(self, field, request, **kw):
        if field.name in ("atributos", "ausentes"):
            kw["queryset"] = Caracteristica.objects.filter(
                grupo="privativa" if self.model == Imovel else "condomínio"
            )
        return super().formfield_for_manytomany(field, request, **kw)

    def foto(self, o):
        return mini(o.capa)

    def suspender(self, r, q):
        q.update(situacao="suspenso", atualizacao=timezone.now())

    def arquivar(self, r, q):
        q.update(situacao="arquivado", atualizacao=timezone.now())

    def destacar(self, r, q):
        q.update(destaque=True)

    def publicar(self, r, q):
        for o in q:
            try:
                o.situacao = "publicado"
                o.full_clean()
                if isinstance(o, Imovel) and not any(a.ativa for a in o.ofertas.all()):
                    raise ValidationError("Falta oferta vigente.")
                o.save()
            except ValidationError as e:
                self.message_user(r, str(o) + " " + str(e), messages.ERROR)


@admin.register(Imovel)
class Imoveis(Cadastro):
    formfield_overrides = {m.DecimalField: {"localize": True}}
    inlines = [Negociacao, Fotos]
    list_display = [
        "foto",
        "codigo",
        "titulo",
        "bairro",
        "tipo",
        "precos",
        "estado_geo",
        "situacao",
        "atualizacao",
        "previa",
    ]
    list_filter = Cadastro.list_filter + [
        "tipo",
        "ofertas__modalidade",
        ("capa", admin.EmptyFieldListFilter),
    ]
    search_fields = Cadastro.search_fields + ["condominio__titulo"]
    autocomplete_fields = ["bairro", "condominio"]
    fieldsets = [
        CAMPO_GEO,
        (
            "Identificação",
            {"fields": [("codigo", "situacao"), "titulo", "slug", "tipo", "descricao"]},
        ),
        (
            "Localização e privacidade",
            {
                "fields": [
                    "bairro",
                    "condominio",
                    "interno",
                    "rua",
                    "mostrar",
                    "endereco_autorizado",
                ]
            },
        ),
        (
            "Medidas e cômodos",
            {
                "fields": [
                    ("privativa", "construida", "total"),
                    ("terreno", "iptu", "frente"),
                    "topografia",
                    ("quartos", "suites", "banheiros", "vagas"),
                    "andar",
                    "conservacao",
                    "atributos",
                    "ausentes",
                ]
            },
        ),
        (
            "Divulgação",
            {
                "fields": [
                    "capa",
                    "alt",
                    "foco",
                    "destaque",
                    "similar",
                    "investir",
                    "seo",
                    "resumo",
                    "publicado",
                    "atualizacao",
                ]
            },
        ),
    ]

    def previa(self, o):
        return format_html('<a href="/previa/{}/">Prévia</a>', o.codigo)

    def precos(self, o):
        return " / ".join(
            f"{a.modalidade} R$ {a.preco}" for a in o.ofertas.all() if a.ativa
        )


@admin.register(Condominio)
class Predios(Cadastro):
    inlines = [Fotos]
    fieldsets = [
        (
            "Condomínio",
            {
                "fields": [
                    f.name
                    for f in Condominio._meta.fields
                    if f.name not in {f.name for f in Geografia._meta.fields}
                    and f.editable
                    and not f.primary_key
                ]
                + ["atributos", "ausentes", "publicado", "atualizacao"]
            },
        ),
        CAMPO_GEO,
    ]
    list_display = [
        "foto",
        "codigo",
        "titulo",
        "bairro",
        "situacao",
        "unidades",
        "estado_geo",
    ]

    def unidades(self, o):
        return format_html(
            '<a href="/admin/portal/imovel/?condominio__id__exact={}">{} unidades</a>',
            o.pk,
            o.imovel_set.count(),
        )


@admin.register(Story)
class Stories(admin.ModelAdmin):
    list_display = ["imovel", "modalidade", "ordem", "ativo"]
    list_editable = ["ordem", "ativo"]
    autocomplete_fields = ["imovel"]


@admin.register(Visita)
class Visitas(admin.ModelAdmin):
    list_display = ["oferta", "dia", "instante"]
    list_filter = ["dia", "oferta__modalidade"]
    exclude = ["sessao"]

    def has_add_permission(self, r):
        return False

    def has_change_permission(self, *args):
        return False


original = admin.site.index


def painel(request, extra_context=None):
    itens, _ = catalogo()
    return original(
        request,
        dict(
            avisar=not Configuracao.objects.exclude(whatsapp="").exists(),
            resumo=Imovel.objects.values("situacao").annotate(n=Count("id")),
            sem=Imovel.objects.filter(capa="").count(),
            predios=Condominio.objects.count(),
            vendas=sum("venda" in o.disponiveis for o in itens),
            locacoes=sum("aluguel" in o.disponiveis for o in itens),
            ranking=buscar(itens, QueryDict("ordem=popular"))["itens"][:5],
        ),
    )


admin.site.index = painel


@admin.register(PreferenciasBusca)
class Voz(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not PreferenciasBusca.objects.exists() and super().has_add_permission(
            request
        )


@admin.register(TermoBusca)
class Sinonimos(admin.ModelAdmin):
    list_display = [
        "termo",
        "tipo",
        "bairro",
        "condominio",
        "atributo",
        "prioridade",
        "peso",
        "ativo",
    ]
    list_filter = ["ativo"]
    search_fields = ["termo", "normalizado"]
    autocomplete_fields = ["bairro", "condominio", "tipo", "atributo"]


@admin.register(MetricaBusca)
class Estatisticas(Visitas):
    list_display = [
        "dia",
        "canal",
        "modalidade",
        "estado",
        "faixa",
        "quantidade",
        "desconhecidos",
    ]
    list_filter = ["dia", "canal", "estado"]
    exclude = []
