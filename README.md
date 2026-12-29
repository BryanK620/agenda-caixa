# Agenda e Caixa

Sistema web de agendamento e controle de caixa para pequenos serviços, como barbearias, clínicas e pet shops.

## Por que usar

Quem controla a agenda no caderno ou por mensagens corre o risco de marcar dois clientes no mesmo horário e de perder o controle do que entrou e saiu. Este sistema:

- impede dois agendamentos sobrepostos para o mesmo profissional;
- registra a entrada no caixa quando o pagamento é confirmado ou o atendimento é concluído;
- permite que o cliente marque o próprio horário;
- mostra a agenda do dia e o faturamento do dia e do mês.

## Funcionalidades

- **Cadastros:** clientes, profissionais e serviços (duração e preço).
- **Agenda:** status Agendado, Confirmado, Concluído e Cancelado, com calendário mensal.
- **Página do cliente:** escolha de serviço, profissional, dia, horário e forma de pagamento.
- **Pix:** QR Code e "copia e cola" com o valor do serviço.
- **Caixa:** entradas (PIX, cartão, dinheiro) e despesas avulsas.
- **Acessos:** o dono vê tudo; o profissional vê os próprios atendimentos e o próprio caixa.

## Como rodar

Requer Python 3.10 ou superior.

```bash
git clone https://github.com/BryanK620/agenda-caixa.git
cd agenda-caixa
python -m venv .venv
```

Ative o ambiente virtual:

- Windows (PowerShell): `.venv\Scripts\Activate.ps1`
- Linux ou Mac: `source .venv/bin/activate`

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py dados_demo
python manage.py runserver
```

O comando `dados_demo` cria dados fictícios e é opcional. Sem ele, crie o administrador com `python manage.py createsuperuser`.

| Quem | Endereço | Login (dados fictícios) |
|---|---|---|
| Cliente | http://127.0.0.1:8000/agendar/ | não precisa |
| Dono | http://127.0.0.1:8000 | `dono` / `demo12345` |
| Profissional | http://127.0.0.1:8000 | `carlos`, `marina` ou `rafael` / `demo12345` |

## Como usar

1. O dono cadastra serviços e profissionais. Os horários de atendimento ficam em **Horários de atendimento**.
2. Para dar acesso a um profissional, crie o usuário em `/admin` e vincule-o ao cadastro dele.
3. O cliente marca pela página `/agendar/`, ou a equipe marca pelo painel.
4. Na tela do agendamento, confirme o pagamento e conclua o atendimento.
5. Lance as despesas na tela **Caixa**.

### Pix

Defina a chave antes de iniciar o servidor:

- PowerShell: `$env:PIX_CHAVE="sua-chave"`
- Linux ou Mac: `export PIX_CHAVE="sua-chave"`

Opcionalmente, defina `PIX_NOME` e `PIX_CIDADE`. Sem chave, em modo de desenvolvimento, o QR é apenas de demonstração. O QR é estático: **o recebimento deve ser conferido no app do banco**.

## Tecnologias e motivo das escolhas

| Tecnologia | Por quê |
|---|---|
| Python e Django | Login, admin, ORM, formulários e proteção CSRF já vêm prontos |
| Bootstrap 5 | Interface responsiva sem precisar de um front-end separado |
| SQLite | Não exige servidor de banco, o que basta para um negócio pequeno |
| Biblioteca `qrcode` | Gera o QR do Pix em SVG no próprio servidor |

## Decisões de projeto

- **Conflito de horários:** há sobreposição quando `inicio < outro.fim` e `fim > outro.inicio`. A validação fica no model e roda dentro de uma transação, para reduzir o risco de duas gravações simultâneas.
- **Caixa sem duplicidade:** cada agendamento tem no máximo uma entrada (`OneToOneField`).
- **Valores:** `DecimalField` evita erros de arredondamento, e o preço é copiado para o agendamento, então reajustes não alteram o que já foi marcado.
- **Acesso:** as telas exigem login por padrão; apenas as páginas do cliente são públicas. A confirmação da reserva usa um link assinado, difícil de adivinhar.
- **Um único app Django:** o domínio é pequeno e as partes são muito ligadas.

## Testes

```bash
python manage.py test
```

Cobrem conflito de horários, lançamento no caixa, controle de acesso, Pix e a reserva do cliente.

## Antes de usar em produção

O projeto vem configurado para desenvolvimento. Defina `DEBUG=0`, `SECRET_KEY` e `ALLOWED_HOSTS`, use um servidor WSGI, sirva os arquivos estáticos e comece com um banco novo, sem os usuários de demonstração.

## Limitações e próximos passos

- Confirmação automática do Pix (API de pagamento e webhook).
- Estorno de pagamentos.
- Limite de requisições e verificação de telefone na página pública.
- Cancelamento automático de reservas não pagas.
