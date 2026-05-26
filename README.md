# Débitos Veiculares API

Serviço de consulta e simulação de pagamento de débitos veiculares. Consulta
múltiplos provedores externos (em formatos diferentes), normaliza os dados em um
modelo canônico, aplica juros simples por atraso e monta opções de pagamento
(PIX e cartão de crédito), com fallback resiliente entre provedores.

## Como rodar

Requer Python 3.10+.

```bash
python -m venv .venv

pip install -r requisitos.txt

python manage.py runserver
```

### Endpoint

`POST /api/v1/debitos/consulta`

```bash
curl -X POST http://localhost:8000/api/v1/debitos/consulta \
  -H "Content-Type: application/json" \
  -d '{"placa": "ABC1234"}'
```

### Placas de exemplo

A fonte simulada já traz placas para cada cenário (também disponíveis como
exemplos no Swagger):

| Placa | Resultado |
|---|---|
| `ABC1234` | 200 — placa antiga, IPVA (atinge teto) + MULTA |
| `BRA2E19` | 200 — placa Mercosul, inclui débito não vencido (sem juros) |
| `XYZ9999` | 200 — sem débitos (lista vazia / `<debts/>`) |
| `ABC123` | 400 — `invalid_plate` |
| `LIC0001` | 422 — `unknown_debt_type` |
| `ERR0001` | 503 — `all_providers_unavailable` (provedores em timeout) |

Corpo com campo extra (ex.: `{"placa":"ABC1234","documento":"1"}`) → 400
`invalid_request`.

### Documentação (Swagger / OpenAPI)

- Swagger UI: `http://localhost:8000/api/docs/`
- Redoc: `http://localhost:8000/api/redoc/`
- Schema OpenAPI: `http://localhost:8000/api/schema/`

Gerado automaticamente com **drf-spectacular**.

### Testes

```bash
pytest
```

## Arquitetura

Adotei **Ports & Adapters (Arquitetura Hexagonal)**, isolando as três
responsabilidades pedidas no enunciado — integração, domínio e pagamento — em
camadas com dependências apontando sempre para dentro (o domínio não conhece
Django nem os provedores).

```
debts/
├── domain/            # Regras de negócio puras (sem Django)
│   ├── models.py      # Modelo canônico + validação de placa
│   ├── interest.py    # Juros (Strategy + registry) e data de referência
│   ├── payment.py     # PIX e cartão (Price/PMT), montagem das opções
│   ├── rounding.py    # Arredondamento HALF_UP, 2 casas
│   └── exceptions.py  # Erros de domínio -> status HTTP
├── application/
│   └── service.py     # Caso de uso (orquestra validação/consulta/cálculo)
├── infrastructure/
│   ├── logging.py     # Log estruturado JSON + mascaramento de placa (LGPD)
│   └── providers/     # Adapters dos provedores + resiliência
│       ├── base.py        # Port DebtProvider + erros
│       ├── provider_a.py  # Adapter JSON
│       ├── provider_b.py  # Adapter XML
│       ├── resilience.py  # Retry com backoff + Circuit Breaker (Decorator)
│       └── chain.py       # Fallback entre provedores
└── interfaces/        # Camada HTTP (Django/DRF)
    ├── views.py, serializers.py, urls.py
    ├── exception_handler.py  # Erros de domínio -> JSON
    └── middleware.py         # Limite de corpo (1 MiB) + log de requisição
```

### Padrões utilizados

- **Ports & Adapters (Hexagonal):** o domínio define o *port* `DebtProvider`;
  cada provedor externo é um *adapter* concreto. Trocar/adicionar provedores não
  afeta o domínio.
- **Strategy + Registry (juros):** cada tipo de débito tem uma estratégia de
  cálculo (`IPVAInterest`, `MultaInterest`). Adicionar um novo tipo é registrar
  uma nova `InterestStrategy` no registry — sem `if/else` espalhado.
- **Adapter (provedores):** `ProviderA` (JSON) e `ProviderB` (XML) traduzem
  formatos externos heterogêneos para o `CanonicalDebt`.
- **Decorator (resiliência):** `ResilientProvider` envolve qualquer
  `DebtProvider` adicionando *retry com backoff exponencial* e *circuit breaker*
  de forma transparente.
- **Chain of Responsibility / fallback:** `ProviderChain` tenta os provedores na
  ordem configurada e usa o primeiro que responder.
- **Use Case / Service:** `DebtConsultationService` orquestra o fluxo e mantém a
  camada HTTP fina.

## Regras de negócio implementadas

- **Data de referência fixa (UTC):** `2024-05-10`.
- **Juros simples:** IPVA 0,33%/dia com teto de 20% sobre o valor do juro;
  MULTA 1,00%/dia sem teto. Débito não vencido (`dias_atraso ≤ 0`) → juros 0.
- **Arredondamento:** HALF_UP, 2 casas, via `Decimal`. Valores monetários saem
  como **strings** para evitar perda de precisão de float.
- **PIX:** 5% de desconto aplicado ao `valor_base` de **cada** opção.
- **Cartão:** 1x à vista; 6x e 12x via Price/PMT a 2,5% a.m.
- **Opções parciais:** `SOMENTE_<TIPO>` (singular), agregando múltiplos débitos
  do mesmo tipo.

A saída para a placa `ABC1234` reproduz exatamente o JSON esperado no enunciado.

## Tratamento de erros

| Cenário | HTTP | Corpo |
|---|---|---|
| Placa fora do padrão Mercosul/antigo | 400 | `{"error":"invalid_plate"}` |
| Campos desconhecidos / corpo inválido | 400 | `{"error":"invalid_request", ...}` |
| Tipo de débito desconhecido | 422 | `{"error":"unknown_debt_type","type":"<TIPO>"}` |
| Corpo acima de 1 MiB | 413 | `{"error":"payload_too_large"}` |
| Todos os provedores falham | 503 | `{"error":"all_providers_unavailable"}` |

## Casos de borda cobertos por testes

- Zero débitos (lista vazia / `<debts/>` autofechado no XML).
- Todos os provedores indisponíveis.
- Tipo de débito desconhecido.
- Débito não vencido (`dias_atraso ≤ 0`).
- Placa inválida.
- Fallback: 1º provedor falha, 2º responde.
- Retry com backoff e circuit breaker (abertura, short-circuit e half-open).

## Estratégia para dados divergentes entre provedores

Os provedores são consultados em **ordem de prioridade** e o serviço usa a
resposta do **primeiro provedor saudável** (a fonte mais confiável fica primeiro
na cadeia). Não há merge entre provedores: isso evita combinar dados
inconsistentes (ex.: valores diferentes para a mesma placa) e mantém o resultado
determinístico.

Evoluções possíveis, caso houvesse requisito de reconciliação:
- *Quorum/voto* entre provedores e escolha do valor majoritário;
- Política "mais conservadora" (maior valor) ou "mais recente" (por data de
  emissão), registrando divergências em log estruturado para auditoria.

## Trade-offs e decisões técnicas

- **Sem banco de dados / sem autenticação:** conforme o enunciado. As respostas
  dos provedores são simuladas em memória (`providers/data.py`); cada adapter as
  serializa para JSON/XML, exercitando o parsing real.
- **`Decimal` em todo o domínio:** precisão monetária garantida; conversão para
  string só na borda HTTP (presenter).
- **Serializers de saída só para documentação:** o corpo é montado por um
  presenter para controlar exatamente o formato string dos valores; os
  serializers descrevem o schema no Swagger.
- **Circuit breaker em memória, por processo:** suficiente para o escopo; em
  produção com múltiplas instâncias, o estado seria compartilhado (ex.: Redis).

### Divergência do enunciado (justificada)

O enunciado tem duas formulações para o 422: a seção de regras diz que *qualquer*
tipo não previsto deve gerar 422 ("não silenciar, não converter para OUTROS"),
enquanto a seção de requisitos cita "quando **todos** os débitos são de tipo
desconhecido". Adotei a interpretação mais estrita e segura: **qualquer** débito
de tipo desconhecido gera 422 com o `type` do débito ofensor, pois não há regra
de juros para calculá-lo e silenciar mascararia a inconsistência.

## Melhorias futuras

- Provedores reais via HTTP com timeouts configuráveis (substituindo a fonte
  simulada, mantendo o mesmo *port*).
- Cache de consultas por placa com TTL curto.
- Circuit breaker distribuído e métricas (Prometheus) de taxa de fallback.
- Reconciliação de divergências entre provedores (ver estratégia acima).
- Correlation-id por requisição nos logs estruturados.
