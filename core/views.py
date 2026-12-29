from django.contrib import messages
import calendar
from datetime import date, timedelta
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q, Sum
from django.forms import modelform_factory
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST
from .forms import AgendamentoForm, CadastroForm, DespesaForm
from .pix import qr_svg
from .models import Agendamento, Cliente, Lancamento, Profissional, Servico

CADASTROS = {
    "clientes": (Cliente, ["nome", "telefone", "ativo"]),
    "profissionais": (Profissional, ["nome", "especialidade", "usuario", "ativo"]),
    "servicos": (Servico, ["nome", "duracao", "preco", "ativo"]),
}

def dia_escolhido(request):
    try:
        return parse_date(request.GET.get("data", "")) or timezone.localdate()
    except ValueError:
        return timezone.localdate()

def meu(user):
    return None if user.is_staff else Profissional.objects.filter(usuario=user).first()

def agenda_de(user):
    qs = Agendamento.objects.select_related("cliente", "profissional", "servico", "criado_por")
    return qs if user.is_staff else qs.filter(profissional__usuario=user)

def caixa_de(user):
    qs = Lancamento.objects.all()
    return qs if user.is_staff else qs.filter(agendamento__profissional__usuario=user)

def totais(user, **filtro):
    t = caixa_de(user).filter(**filtro).aggregate(
        entradas=Sum("valor", filter=Q(tipo="ENTRADA"), default=0),
        despesas=Sum("valor", filter=Q(tipo="DESPESA"), default=0))
    t["saldo"] = t["entradas"] - t["despesas"]
    return t

def grafico(user, dia):
    meses, n = [], dia.year * 12 + dia.month - 1
    for i in range(n - 5, n + 1):
        ano, mes = divmod(i, 12)
        qs = agenda_de(user).filter(inicio__year=ano, inicio__month=mes + 1).exclude(status="CANCELADO")
        meses.append({"nome": f"{mes + 1:02}/{ano}", "total": qs.count(), "feitos": qs.filter(status="CONCLUIDO").count()})
    maior = max([m["total"] for m in meses] + [1])
    for m in meses:
        m["h1"], m["h2"] = m["total"] * 100 // maior, m["feitos"] * 100 // maior
    return meses

def dashboard(request):
    dia, u = dia_escolhido(request), request.user
    hoje = timezone.localdate()
    ativos = agenda_de(u).exclude(status="CANCELADO")
    return render(request, "core/dashboard.html", {
        "dia": dia, "agenda": agenda_de(u).filter(inicio__date=dia), "grafico": grafico(u, hoje),
        "n_hoje": ativos.filter(inicio__date=hoje).count(),
        "n_amanha": ativos.filter(inicio__date=hoje + timedelta(1)).count(),
        "n_prof": Profissional.objects.filter(ativo=True).count(),
        "fat_dia": totais(u, data=hoje)["entradas"],
        "fat_mes": totais(u, data__year=hoje.year, data__month=hoje.month)["entradas"]})

def calendario(request):
    dia = dia_escolhido(request).replace(day=1)
    semanas = calendar.Calendar(6).monthdatescalendar(dia.year, dia.month)
    itens = {}
    for a in agenda_de(request.user).exclude(status="CANCELADO").filter(
            inicio__date__range=(semanas[0][0], semanas[-1][-1])):
        itens.setdefault(timezone.localdate(a.inicio), []).append(a)
    return render(request, "core/calendario.html", {
        "mes": dia, "hoje": timezone.localdate(),
        "antes": (dia - timedelta(1)).replace(day=1), "depois": (dia + timedelta(32)).replace(day=1),
        "semanas": [[(d, itens.get(d, [])) for d in s] for s in semanas]})

def agendamento_form(request, pk=None):
    obj = get_object_or_404(agenda_de(request.user), pk=pk) if pk else None
    if obj and obj.status in ("CONCLUIDO", "CANCELADO"):
        messages.error(request, "Agendamentos encerrados não podem ser editados.")
        return redirect("dashboard")
    prof = meu(request.user)
    if not request.user.is_staff and not prof:
        raise PermissionDenied
    form = AgendamentoForm(request.POST or None, instance=obj, profissional=prof)
    if form.is_valid():
        if not obj:
            form.instance.criado_por = request.user
        try:
            salvo = form.save()
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, "Agendamento salvo.")
            return redirect("detalhe", pk=salvo.pk)
    return render(request, "core/form.html", {"form": form, "titulo": "Agendamento"})

def detalhe(request, pk):
    ag = get_object_or_404(agenda_de(request.user), pk=pk)
    pago = Lancamento.objects.filter(agendamento=ag).first()
    ctx = {"a": ag, "pagamento": pago, "formas": Lancamento.Forma.choices}
    if ag.forma_prevista == "PIX" and not pago and ag.status != "CANCELADO":
        ctx["qr"], ctx["copia"] = qr_svg(ag.valor, f"AG{ag.pk}")
    return render(request, "core/detalhe.html", ctx)

@require_POST
def mudar_status(request, pk):
    ag = get_object_or_404(agenda_de(request.user), pk=pk)
    acao = request.POST.get("acao")
    try:
        if acao == "concluir":
            ag.concluir(request.POST.get("forma_pagamento", ""))
        elif acao == "receber":
            ag.receber(request.POST.get("forma_pagamento", ""))
        elif acao in ("CONFIRMADO", "CANCELADO") and ag.status != "CANCELADO":
            ag.status = acao
            ag.save()
        else:
            raise ValidationError("Ação não permitida.")
        messages.success(request, "Status atualizado.")
    except ValidationError as erro:
        messages.error(request, " ".join(erro.messages))
    return redirect("detalhe", pk=pk)

def caixa(request):
    dia = dia_escolhido(request)
    if request.method == "POST" and not request.user.is_staff:
        raise PermissionDenied
    form = DespesaForm(request.POST or None, initial={"data": dia})
    form.instance.tipo = Lancamento.Tipo.DESPESA
    if form.is_valid():
        d = form.save()
        messages.success(request, "Despesa lançada.")
        return redirect(f"/caixa/?data={d.data:%Y-%m-%d}")
    return render(request, "core/caixa.html", {
        "dia": dia, "form": form, "total": totais(request.user, data=dia),
        "lancamentos": caixa_de(request.user).filter(data=dia)})

def lista(request, tipo):
    model = CADASTROS[tipo][0]
    return render(request, "core/lista.html", {"tipo": tipo, "itens": model.objects.all(),
        "titulo": model._meta.verbose_name})

def cadastro_form(request, tipo, pk=None):
    model, campos = CADASTROS[tipo]
    if tipo != "clientes" and not request.user.is_staff:
        raise PermissionDenied
    obj = get_object_or_404(model, pk=pk) if pk else None
    Form = modelform_factory(model, form=CadastroForm, fields=campos)
    form = Form(request.POST or None, instance=obj)
    if form.is_valid():
        form.save()
        messages.success(request, "Cadastro salvo.")
        return redirect("lista", tipo=tipo)
    return render(request, "core/form.html", {"form": form, "titulo": model._meta.verbose_name})
