# Agenda e Caixa

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Abra http://127.0.0.1:8000, entre com o usuário criado e cadastre cliente, profissional e serviço.
Testes: `python manage.py test`

Produção: defina `DEBUG=0`, `SECRET_KEY` e `ALLOWED_HOSTS`, rode `collectstatic` e use um servidor WSGI.

## Atualização
`pip install -r requirements.txt` e `python manage.py migrate`.

**Pix:** antes do `runserver`, defina a chave. PowerShell: `$env:PIX_CHAVE="sua-chave"`; Linux/Mac: `export PIX_CHAVE="sua-chave"`.
Opcionais: `PIX_NOME` e `PIX_CIDADE`. Telefone como chave usa o formato `+5521999999999`.

**Profissional:** crie o usuário em `/admin` (sem marcar "membro da equipe") e vincule-o no cadastro do profissional.
O dono usa o superusuário.

## Demonstração
`python manage.py migrate`, depois `python manage.py dados_demo` e `runserver`.
Painel: http://127.0.0.1:8000 (dono / demo12345). Cliente: http://127.0.0.1:8000/agendar/
Antes de publicar, use um banco novo: as senhas de demonstração são conhecidas.
