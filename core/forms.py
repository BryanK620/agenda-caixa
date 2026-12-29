from django import forms
from .models import Agendamento, Lancamento

class Bootstrap:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            w = campo.widget
            w.attrs["class"] = ("form-check-input" if isinstance(w, forms.CheckboxInput)
                else "form-select" if isinstance(w, forms.Select) else "form-control")

def data_hora():
    return forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")

class AgendamentoForm(Bootstrap, forms.ModelForm):
    class Meta:
        model = Agendamento
        fields = ["cliente", "profissional", "servico", "inicio", "fim", "forma_prevista"]
        widgets = {"inicio": data_hora(), "fim": data_hora()}

    def __init__(self, *args, profissional=None, **kwargs):
        super().__init__(*args, **kwargs)
        if profissional:
            self.fields["profissional"].queryset = self.fields["profissional"].queryset.filter(pk=profissional.pk)
            self.initial["profissional"] = profissional.pk
        for nome in ("cliente", "profissional", "servico"):
            self.fields[nome].queryset = self.fields[nome].queryset.filter(ativo=True)

    def _post_clean(self):
        mudou = set(self.changed_data)
        if self.instance.pk and "servico" in mudou:
            self.instance.valor = None
        if mudou & {"inicio", "servico"} and "fim" not in mudou:
            self.cleaned_data["fim"] = self.instance.fim = None
        super()._post_clean()

class CadastroForm(Bootstrap, forms.ModelForm):
    pass

class DespesaForm(Bootstrap, forms.ModelForm):
    class Meta:
        model = Lancamento
        fields = ["descricao", "valor", "forma_pagamento", "data"]
        widgets = {"data": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
