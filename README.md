# Cantina Já

Aplicação web para pedir em uma cantina de faculdade e retirar no intervalo, sem pegar fila. A pessoa monta o pedido, escolhe o horário de retirada, paga com um Pix de teste e acompanha a situação do pedido.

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

## Gateway e fluxo de pagamento

O gateway escolhido foi o do Juntos Se Faz, em staging. A integração segue a documentação pública: `POST /payments` para criar o Pix e `POST /payments/{id}/approve`, `/cancel` e `/refund` para mudar o estado.

**Situação da integração:** ela foi testada com respostas simuladas no formato da documentação. Ainda não foi executada contra o staging real, porque isso exige criar uma conta e ativar um token. Por isso o projeto vem com um simulador local, que é o padrão e permite avaliar o fluxo inteiro sem conta. Para usar o staging, defina `PAYMENT_GATEWAY=juntosefaz` e `JUNTOSEFAZ_TOKEN` no `.env`.

1. O front-end envia o nome, o horário e os itens para `POST /api/orders`.
2. O back-end valida os dados, calcula o total com os preços do banco e salva o pedido.
3. O front-end chama `POST /api/orders/{id}/payment`, e o back-end cria o Pix no gateway.
4. O botão "Simular pagamento" chama `/payment/approve`, e o pedido passa para pago.
5. Um pagamento pendente pode ser cancelado e um aprovado pode ser estornado.

O staging não guarda estado e aceita qualquer ação. Por isso é o back-end que controla quais mudanças são permitidas, e uma mudança inválida recebe HTTP 409. Se o gateway falhar, a API responde 502 e o pedido continua aberto para uma nova tentativa.

## Segurança

- O token do gateway fica só no back-end e nunca vai para o navegador.
- O preço enviado pelo navegador é ignorado.
- Os pedidos usam UUID, então não dá para achar o de outra pessoa trocando um número na URL.
- Os dados são validados no front-end e de novo no back-end.

Limites desta versão: não há login, então quem tem o link de um pedido consegue alterá-lo. O endpoint que simula a aprovação só faz sentido em ambiente de testes. Em produção, a confirmação viria de um webhook assinado pelo gateway.

## Testes

```powershell
.venv\Scripts\python -m pytest
```

No Linux ou macOS, use `.venv/bin/python -m pytest`.

## Uso de inteligência artificial

- **Ferramenta:** Claude, da Anthropic, pelo Claude Code.
- **Onde foi usada:** a IA escreveu a primeira versão do código, da interface, dos testes e deste README, a partir do enunciado do desafio.
- **Como foi conduzido:** o autor definiu o que devia ser entregue e os limites do projeto, como não depender de conta no gateway nem expor credenciais.
- **Como o código foi validado e testado:** com testes automatizados em pytest, que rodam a cada push, e com uma execução do fluxo completo em um navegador (pedido, pagamento, estorno, histórico e Swagger). Essa verificação também foi feita com a IA.
