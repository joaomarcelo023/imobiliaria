from django import forms
from django.db import models
from django.contrib import admin
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe
from .geo import Mapa, Referencia, config


class Recursos:
    css = {"all": ["vendor/leaflet/leaflet.css", "geo/mapa.css"]}
    js = ["vendor/leaflet/leaflet.js", "geo/base.js", "geo/editor.js"]


class FiltroMapa(admin.SimpleListFilter):
    title = "Localização geográfica"
    parameter_name = "geografia"

    def lookups(self, r, a):
        return [
            ("sem", "Sem posição"),
            ("revisar", "Aguardando revisão"),
            ("exata", "Exata"),
            ("aproximada", "Aproximada"),
            ("regional", "Regional"),
            ("oculta", "Oculta"),
            ("predio", "Herdada"),
        ]

    def queryset(self, r, q):
        v = self.value()
        if v == "sem":
            return q.filter(lat_publica=None, origem="propria")
        if v == "revisar":
            return q.exclude(precisao="oculta").filter(aprovado_em=None)
        if v == "predio":
            return q.filter(origem=v)
        return q.filter(precisao=v) if v else q


class FormGeo(forms.ModelForm):
    confirmar_mapa = forms.BooleanField(
        required=False,
        label="Revisei o ponto e autorizo a divulgação desta localização",
    )

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for k, f in self.fields.items():
            if k.startswith(("lat_", "lng_")):
                f.localize = True
                f.widget = forms.TextInput()

    def _post_clean(self):
        super()._post_clean()
        if self.errors:
            return
        o = self.instance
        try:
            o.conferir()
            if (
                o.exibir_no_mapa
                and o.assinatura() != o.aprovacao
                and not self.cleaned_data.get("confirmar_mapa")
            ):
                self.add_error(
                    "confirmar_mapa", "Revise e confirme a posição antes de exibir."
                )
        except forms.ValidationError as exc:
            self.add_error(None, exc)


CAMPO_GEO = (
    "Localização geográfica",
    dict(
        fields=[
            ("precisao", "origem"),
            "referencia",
            ("lat_real", "lng_real"),
            ("lat_publica", "lng_publica"),
            "faixa_m",
            "editor_geo",
            "notas_geo",
            "exibir_no_mapa",
            "confirmar_mapa",
            "aprovado_por",
            "aprovado_em",
        ]
    ),
)


def editor_geo(obj=None):
    cfg = config().publica()
    if obj and obj.pk and not isinstance(obj, Referencia):
        from .catalogo import catalogo

        itens, cs = catalogo(leve=True)
        item = (
            next((o for o in itens if o.pk == obj.pk), None)
            if hasattr(obj, "tipo_id")
            else cs.get(obj.pk)
        )
        cfg["salvo"] = item.ponto(getattr(item, "predio", None)) if item else None
    return mark_safe(render_to_string("mapa/editor.html", dict(geo=cfg)))


editor_geo.short_description = "Posicionar"


class CadastroGeo:
    editor_geo = staticmethod(editor_geo)

    def save_model(self, request, obj, form, change):
        if obj.exibir_no_mapa and form.cleaned_data.get("confirmar_mapa"):
            obj.confirmar(request.user)
        super().save_model(request, obj, form, change)

    @admin.action(description="Retirar do mapa e cancelar aprovação")
    def retirar_mapa(self, request, qs):
        qs.update(
            exibir_no_mapa=False, aprovacao="", aprovado_em=None, aprovado_por=None
        )

    @admin.display(description="Mapa")
    def estado_geo(self, o):
        if o.precisao == "oculta":
            return "Oculta"
        return (
            o.get_precisao_display()
            if o.exibir_no_mapa and o.aprovado_em
            else "Aguardando revisão"
        )


@admin.register(Mapa)
class ConfigMapa(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not Mapa.objects.exists() and super().has_add_permission(request)

    formfield_overrides = {models.DecimalField: {"localize": True}}


class FormRef(forms.ModelForm):
    class Meta:
        model = Referencia
        fields = "__all__"
        localized_fields = ("lat", "lng")
        widgets = {"lat": forms.TextInput(), "lng": forms.TextInput()}


@admin.register(Referencia)
class Referencias(admin.ModelAdmin):
    form = FormRef
    list_display = ("nome", "bairro", "categoria", "prioridade", "ativa", "revisao")
    search_fields = ("nome", "aliases")
    list_filter = ("ativa", "categoria")
    prepopulated_fields = {"slug": ("nome",)}
    readonly_fields = ("editor_geo",)
    editor_geo = staticmethod(editor_geo)
    Media = Recursos
