"""Página aberta para o cliente. Não expõe dados de outros clientes."""
from datetime import datetime, timedelta
from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import Agendamento, Cliente, Expediente, Lancamento, Profissional, Servico
from .pix import qr_svg

def horarios_livres(profissional, servico, dia):
    duracao, passo = timedelta(minutes=servico.duracao), timedelta(minutes=30)
    ocupados = list(Agendamento.objects.filter(profissional=profissional, inicio__date=dia)
        .exclude(status="CANCELADO").values_list("inicio", "fim"))
    livres = []
    for e in Expediente.objects.filter(profissional=profissional, dia_semana=dia.weekday()):
        t = timezone.make_aware(datetime.combine(dia, e.inicio))
        limite = timezone.make_aware(datetime.combine(dia, e.fim))
        while t + duracao <= limite:
            if t > timezone.now() and not any(t < f and t + duracao > i for i, f in ocupados):
                livres.append(t)
            t += passo
    return livres

def escolhido(model, valor):
    return model.objects.filter(pk=valor, ativo=True).first() if valor.isdecimal() else None

@login_not_required
def agendar(request):
    q = request.GET
    servico = escolhido(Servico, q.get("servico", ""))
    prof = escolhido(Profissional, q.get("profissional", ""))
    dias, horas, dia, erro = [], [], None, ""
    if servico and prof:
        hoje = timezone.localdate()
        agenda = {d: horarios_livres(prof, servico, d) for d in (hoje + timedelta(i) for i in range(14))}
        dias = [d for d, h in agenda.items() if h]
        dia = next((d for d in dias if d.isoformat() == q.get("data")), dias[0] if dias else None)
        horas = agenda.get(dia, [])
    if request.method == "POST" and servico and prof:
        nome = request.POST.get("nome", "").strip()[:100]
        fone = "".join(c for c in request.POST.get("telefone", "") if c.isdigit())
        forma = request.POST.get("forma", "")
        inicio = next((h for h in horas if h.isoformat() == request.POST.get("horario")), None)
        if not (nome and 10 <= len(fone) <= 13 and forma in Lancamento.Forma.values):
            erro = "Preencha nome, telefone com DDD e forma de pagamento."
        elif not inicio:
            erro = "Esse horário não está mais disponível. Escolha outro."
        elif Agendamento.objects.filter(cliente__telefone=fone, inicio__gt=timezone.now(),
                status__in=["AGENDADO", "CONFIRMADO"]).count() >= 3:
            erro = "Este telefone já tem 3 horários marcados. Fale com o estabelecimento."
        else:
            try:
                with transaction.atomic():
                    cliente = Cliente.objects.filter(nome=nome, telefone=fone).first() \
                        or Cliente.objects.create(nome=nome, telefone=fone)
                    ag = Agendamento.objects.create(cliente=cliente, profissional=prof, servico=servico,
                        inicio=inicio, forma_prevista=forma)
                return redirect("reserva", token=signing.dumps(ag.pk, salt="reserva"))
            except ValidationError:
                erro = "Esse horário acabou de ser ocupado. Escolha outro."
    return render(request, "core/agendar.html", {
        "servicos": Servico.objects.filter(ativo=True), "profissionais": Profissional.objects.filter(ativo=True),
        "servico": servico, "prof": prof, "dias": dias, "dia": dia, "horas": horas, "erro": erro,
        "formas": Lancamento.Forma.choices, "dados": request.POST})

@login_not_required
def reserva(request, token):
    try:
        pk = signing.loads(token, salt="reserva", max_age=60 * 60 * 24 * 30)
    except signing.BadSignature:
        raise Http404
    a = get_object_or_404(Agendamento, pk=pk)
    ctx = {"a": a, "pago": a.pago}
    if a.forma_prevista == "PIX" and not a.pago and a.status != "CANCELADO":
        ctx["qr"], ctx["copia"] = qr_svg(a.valor, f"AG{a.pk}")
        ctx["demo"] = settings.PIX_DEMO
    return render(request, "core/reserva.html", ctx)
