# Guia de estudos | ResolveTI

**Meta:** entender o fluxo de um chamado bem o suficiente para depurá-lo, modificá-lo e explicá-lo em entrevista. Este projeto foi desenvolvido com assistência de IA. Ao apresentá-lo, diga quais partes você conseguiu reproduzir, explicar ou alterar por conta própria; não atribua a si etapas que não fez.

## 1. Trace o caminho de uma abertura

1. Abra `resolveti/templates/new.html`: o HTML gera campos com `name`. Ao clicar em **Registrar chamado**, o navegador envia um POST com os valores do formulário.
2. Abra `ticket_new` em `resolveti/__init__.py`: a rota transforma o corpo em `request.form` e passa para `create_ticket`. Um dado inválido volta ao formulário com a mensagem e os valores anteriores.
3. Em `service.py`, `create_ticket` confere tamanho, opções e existência do solicitante. Grava o chamado e o primeiro evento na mesma transação.
4. O SQLite atribui o ID. `present` monta o protocolo como `RT-000001`. A rota redireciona (303) à página do chamado, permitindo atualizar a página sem reenviar o formulário.
5. Jinja monta o HTML com os dados escapados. O Bootstrap fornece grade e componentes de base; `style.css` dá a aparência; `app.js` atualiza o contador de caracteres. O JavaScript não é necessário para gravar o chamado.

A rota JSON reutiliza a função `create_ticket`, mas lê um corpo JSON e retorna 201 em vez de redirecionar. Essa separação evita criar duas versões da mesma regra.

## 2. API REST na prática

Uma API fornece operações para outro programa. Ela é organizada em recursos: por exemplo, `/api/chamados` é a coleção e `/api/chamados/1` é um item.

- **GET** lê o recurso. Não deve mudar o banco.
- **POST** cria um recurso na coleção. Neste projeto, responde 201 e aponta o novo recurso no cabeçalho `Location`.
- **PUT** atualiza um chamado. Aqui o status é obrigatório; categoria e prioridade mantêm os valores atuais quando omitidas. Uma nota, quando fornecida, é acrescentada ao histórico. Em uma API pública de produção, eu consideraria um endpoint separado para notas e PATCH para atualizações parciais.
- **DELETE** arquiva. Um GET posterior devolve 404, mas banco e histórico conservam o registro para fins de rastreabilidade. A operação não devolve corpo no sucesso (204).

A interface atual usa formulários HTML diretamente. Para aprender como um frontend JavaScript poderia consumir a API, experimente no console do navegador **na página local**:

```javascript
const resposta = await fetch("/api/chamados?status=aberto");
if (!resposta.ok) throw new Error("Falha ao consultar chamados.");
const chamados = await resposta.json();
console.table(chamados.map(({ protocol, title }) => ({ protocol, title })));
```

## 3. Banco, SQL e decisões

- `requesters` guarda os solicitantes. `tickets.requester_id` os referencia. É uma relação de um solicitante para vários chamados.
- `history.ticket_id` referencia o chamado. É uma relação de um chamado para vários eventos. A conexão ativa `PRAGMA foreign_keys = ON` para conferir as referências.
- Atualização da situação e registro da ocorrência devem acontecer juntos. `with db:` confirma se deu certo e desfaz em caso de exceção; `BEGIN IMMEDIATE` em mudanças de status e no arquivamento evita a leitura de uma versão intermediária entre dois escritores.
- `CHECK` protege valores permitidos e a coerência entre status resolvido e data de resolução. O backend ainda valida antes para devolver mensagens compreensíveis.
- A busca usa `JOIN` para resolver o nome do solicitante. SQL e valor são passados separadamente, por exemplo:

```python
linhas = db.execute(
    "SELECT title FROM tickets WHERE category = ? AND archived_at IS NULL",
    ("Rede",),
).fetchall()
```

O `?` é um parâmetro, não uma interpolação de texto. Não troque por concatenação de valores enviados pelo usuário. A consulta de filtros inclui apenas nomes de colunas fixados pelo código e continua a passar seus valores separadamente. A busca textual trata `%` e `_` como caracteres literais.

- O painel usa `GROUP BY status` com `COUNT(*)`, exclui os arquivados e soma os grupos para o indicador total. Eventos e datas são salvos em UTC.
- O arquivamento lógico facilita a auditoria, mas é diferente de excluir definitivamente dados pessoais. O projeto não implementa política de retenção.

## 4. Como os testes funcionam

`tests/test_helpdesk.py` cria uma instância Flask com arquivo SQLite temporário novo por teste. O cliente de teste simula requisições sem abrir uma porta. Os asserts verificam código HTTP e efeitos no banco: abertura com histórico, filtros, validação do solicitante, encerramento e reabertura, preservação do histórico no arquivamento, formulário e carga fictícia sem duplicação. Para ver um teste isolado:

```bash
python -m pytest -q tests/test_helpdesk.py -k resolution
```

## 5. Exercícios para ganhar autonomia

1. **Básico:** inclua uma categoria no esquema e no código. Rode com um banco novo de teste (não apague um banco que queira preservar) e adicione um teste de cadastro para a opção nova.
2. **Básico:** escreva um teste em que uma nota com mais de 1.000 caracteres retorna 400 e o histórico fica intacto.
3. **Intermediário:** acrescente um filtro por data inicial. Valide a data no Python e passe o valor por parâmetro SQL. Teste a virada de um dia.
4. **Intermediário:** adicione um indicador de chamados abertos com prioridade alta. Compare manualmente o resultado com dois ou três registros conhecidos.
5. **Desafio:** separe as notas em POST `/api/chamados/{id}/notas` e implemente PATCH para atualizar campos sem exigir todos. Explique a diferença e teste o contrato em `docs/API.md`.

## 6. Perguntas de entrevista

- **O que acontece da tela até o banco?** Refaça o caminho HTML → rota → validação → serviço → SQLite → resposta.
- **Por que validade no navegador e também no servidor?** A primeira melhora a experiência; o servidor é a fronteira de confiança e também recebe chamadas sem formulário.
- **Como sabe que o chamado foi resolvido?** Mostre o status, o carimbo de data UTC e o evento registrado na transação.
- **Por que SQLite?** É simples e funciona localmente sem servidor separado. Para cargas concorrentes maiores, reavaliaria armazenamento e configuração, medindo antes.
- **O que testou?** Escolha um caso de erro e um caso de sucesso e mostre o teste correspondente. Para apresentar o que você aprendeu, altere e execute um teste na sua frente antes da entrevista.
- **O que precisaria mudar para uma empresa usar?** Autenticação, perfis de acesso, HTTPS, retenção de dados, backups, limites e revisão de segurança.
