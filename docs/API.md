# API REST do ResolveTI

URL base local: `http://127.0.0.1:5000/api`. Envie JSON em POST e PUT, com `Content-Type: application/json`. A API é didática e não exige autenticação; não a exponha à internet.

| Método e rota | Comportamento | Sucesso |
| --- | --- | --- |
| GET /api/solicitantes | Lista os solicitantes | 200 |
| POST /api/solicitantes | Cadastra nome e departamento | 201 |
| GET /api/chamados | Lista até 250 chamados ativos e aplica filtros | 200 |
| POST /api/chamados | Abre chamado, gera protocolo e cria evento no histórico | 201 e cabeçalho Location |
| GET /api/chamados/{id} | Mostra chamado e histórico | 200 |
| PUT /api/chamados/{id} | Atualiza o atendimento | 200 |
| DELETE /api/chamados/{id} | Arquiva o chamado, preservando histórico no banco | 204 sem corpo |

`id` é o número interno da API. O protocolo exibido é `RT-` seguido do ID com preenchimento mínimo de seis dígitos, por exemplo `RT-000001`. Na lista, use `q`, `category`, `priority` ou `status`, separando parâmetros com `&`. Categorias: `Hardware`, `Software`, `Rede`, `Acesso`, `Outros`. Prioridades: `baixa`, `media`, `alta`. Status: `aberto`, `em_atendimento`, `resolvido`.

No PUT, `status` é obrigatório; `priority` e `category` podem ser omitidos para manter os valores existentes. `note` é opcional e acrescenta um evento ao histórico; reenviar uma nota registra outra entrada. Um PUT repetido sem nota e sem mudança não altera a data de resolução nem cria eventos. O relógio do banco é gravado em UTC (ISO 8601), e a interface converte para Brasília quando a base de fusos está disponível. Se reaberto, o chamado atual perde a data de resolução; a transição anterior permanece no histórico.

## Exemplo do início ao fim

Os exemplos usam Bash. No PowerShell, use `curl.exe` e ajuste o escape do JSON conforme a versão do shell.

```bash
BASE=http://127.0.0.1:5000/api

# 1. Anote o id devolvido após cadastrar este solicitante fictício.
curl -i -X POST "$BASE/solicitantes" -H 'Content-Type: application/json' \
  -d '{"name":"Aline Demo","department":"Laboratório"}'

# 2. Troque 1 abaixo pelo id do solicitante, se diferente.
#    A resposta inclui o id do chamado e o cabeçalho Location.
curl -i -X POST "$BASE/chamados" -H 'Content-Type: application/json' \
  -d '{"requester_id":1,"title":"Wi-Fi instável","description":"Conexão cai na sala de teste.","category":"Rede","priority":"alta"}'

# 3. Use abaixo o id devolvido para o chamado.
CHAMADO=1
curl "$BASE/chamados?status=aberto&category=Rede"
curl "$BASE/chamados/$CHAMADO"
curl -i -X PUT "$BASE/chamados/$CHAMADO" -H 'Content-Type: application/json' \
  -d '{"status":"em_atendimento","note":"Iniciada investigação local."}'
curl -i -X PUT "$BASE/chamados/$CHAMADO" -H 'Content-Type: application/json' \
  -d '{"status":"resolvido","note":"Conexão validada no cenário fictício."}'
curl -i -X DELETE "$BASE/chamados/$CHAMADO"
```

Dados inválidos retornam HTTP 400 e um objeto `{"error":"..."}`. ID inexistente ou arquivado retorna 404, método indisponível retorna 405, corpo grande demais retorna 413 e falha inesperada no SQLite retorna 503 sem mensagens internas do banco.
