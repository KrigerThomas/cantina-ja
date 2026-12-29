# Cantina Já

Aplicação web para pedir em uma cantina de faculdade e retirar no intervalo. A pessoa monta o pedido, escolhe o horário de retirada, paga com um Pix de teste e acompanha a situação do pedido.

Foi feita para o desafio técnico de Estágio Full Stack do Juntos Se Faz. Nenhum pagamento é real.

![Tela da Cantina Já com um pedido aguardando pagamento](docs/tela.png)

## Tecnologias

- Back-end: Python, Flask e SQLAlchemy
- Banco de dados: SQLite
- Front-end: HTML, CSS e JavaScript, sem framework
- Documentação: OpenAPI 3 com Swagger UI
- Testes: pytest, rodando no GitHub Actions

## Como rodar

Precisa do Python 3.11 ou mais novo.

No Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python run.py
```

No Linux ou macOS:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/python run.py
```

Um comando só sobe o front-end e a API:

- Aplicação: http://localhost:5000
- Swagger UI: http://localhost:5000/docs (precisa de internet para carregar o Swagger)

O banco é criado com o cardápio na primeira execução, em `instance/cantina.db`. Para começar do zero, apague esse arquivo.

## Variáveis de ambiente

| Variável | Para que serve | Padrão |
| --- | --- | --- |
| `PAYMENT_GATEWAY` | `local` ou `juntosefaz` | `local` |
| `JUNTOSEFAZ_API_URL` | Endereço da API de staging | URL da documentação |
| `JUNTOSEFAZ_TOKEN` | Token de staging, usado só no back-end | vazio |
| `DATABASE_URL` | Endereço do banco | `sqlite:///cantina.db` |

## Arquitetura

```
app/
  routes.py      endpoints HTTP
  services.py    validação e regras do pedido e do pagamento
  gateways.py    comunicação com o gateway de pagamento
  models.py      tabelas e cardápio inicial
  openapi.py     contrato da API
  static/        front-end e página do Swagger
tests/           testes da API e da integração
```

O banco tem quatro tabelas: `product`, `orders`, `order_item` e `payment`. Os valores são guardados em centavos. O item do pedido guarda uma cópia do nome e do preço, então mudar o cardápio não altera pedidos antigos.

## Pagamento

Usei o gateway do Juntos Se Faz (staging). O front-end nunca fala com ele direto:

1. O front-end manda o pedido para `POST /api/orders`. O back-end valida, calcula o total com os preços do banco e salva.
2. O front-end chama `POST /api/orders/{id}/payment` e o back-end cria o Pix com `POST /payments` no gateway.
3. "Simular pagamento" chama `/payment/approve` e o pedido passa para pago. Também dá para cancelar um Pix pendente ou estornar um pago.

O staging não guarda estado e aceita qualquer ação, então quem decide se a mudança é válida é o back-end (HTTP 409 quando não é). Se o gateway cair, a API responde 502 e o pedido continua aberto para tentar de novo.

A integração foi testada com respostas simuladas no formato da documentação, ainda sem um token real. Por padrão o projeto usa um simulador local, que não precisa de conta. Para usar o staging, coloque no `.env`:

```
PAYMENT_GATEWAY=juntosefaz
JUNTOSEFAZ_TOKEN=seu_token
```

## Limitações

Não tem login: o pedido é acessado por um UUID, e quem tiver esse UUID consegue alterá-lo. A aprovação manual do Pix só existe porque é um ambiente de testes. Em produção isso viria de um webhook assinado pelo gateway.

## Testes

```powershell
.venv\Scripts\python -m pytest
```

No Linux ou macOS, use `.venv/bin/python -m pytest`.

## Uso de inteligência artificial

Usei o Claude (Claude Code) para escrever o código, os testes e a documentação a partir do enunciado. A validação foi feita com os testes do pytest e rodando o fluxo completo no navegador, também com o Claude.
