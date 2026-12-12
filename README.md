# ResolveTI | Central de suporte

Aplicação web de estudo que simula a rotina de um help desk: em vez de espalhar solicitações por planilhas e mensagens, reúne protocolo, responsável pela solicitação, prioridade e histórico em um só lugar. O painel mostra o que ainda está na fila, o que está em atendimento e o que foi resolvido.

![Painel do ResolveTI executado localmente com dados fictícios](docs/screenshots/painel.png)

## O que dá para fazer

- Cadastrar solicitantes por nome e departamento e abrir chamados com um protocolo único.
- Pesquisar pelo protocolo, título ou solicitante; filtrar por categoria, prioridade e status.
- Acompanhar a abertura, as atualizações, as notas e a data de resolução. Reabrir um chamado limpa a data da resolução atual sem apagar seu histórico.
- Consultar indicadores no painel e usar a API REST para listar, abrir, atualizar ou arquivar chamados.
- Usar a demonstração sem serviços externos: toda a base de exemplo é fictícia.

## Tecnologias

Python 3.11+, Flask e Jinja no servidor; SQLite e SQL parametrizado para persistência; HTML, CSS, JavaScript e Bootstrap 5.3.8 no frontend; Pytest nos testes. O CSS do Bootstrap é distribuído localmente, com sua própria licença, para funcionar mesmo sem CDN.

## Executar no computador

Com Python 3.11 ou superior instalado:

```bash
python -m venv .venv
```

Ative com `.venv\Scripts\Activate.ps1` no PowerShell ou `source .venv/bin/activate` no Linux/macOS. Depois, a partir da pasta do projeto:

```bash
python -m pip install -r requirements.txt
python -m flask --app app seed-demo
python -m flask --app app run
```

Abra [localhost:5000](http://127.0.0.1:5000). A base SQLite é criada em `instance/`, pasta ignorada pelo Git. A carga de dados é opcional e não altera um banco que já tenha registros. Sem a demonstração, comece cadastrando um solicitante. Para rodar os testes:

```bash
python -m pytest -q
```

## Estrutura

```text
app.py                 Entrada da aplicação Flask
resolveti/
  __init__.py          Fábrica do app, rotas HTML/API e carga fictícia
  db.py                Conexão e inicialização do SQLite
  schema.sql           Tabelas, restrições e índice de histórico
  service.py           Regras de negócio e consultas SQL
  templates/           HTML renderizado com Jinja
  static/              CSS, JavaScript e Bootstrap local
tests/                 Testes com banco temporário
docs/API.md            Contrato e exemplos de requisições
docs/screenshots/      Capturas reais da demonstração
GUIA_DE_ESTUDOS.md     Explicação, exercícios e roteiro para entrevistas
```

## API e demonstração

- [Documentação da API, códigos HTTP e exemplos práticos](docs/API.md)
- [Detalhe de um chamado com histórico](docs/screenshots/chamado.png)
- [Painel em navegador móvel](docs/screenshots/mobile.png)

## Limites e autoria

Projeto educacional desenvolvido com assistência de inteligência artificial. Foi especificado como exercício de portfólio; não representa um sistema usado por uma empresa, experiência profissional nem resultados de negócio. O código e o guia foram preparados para leitura, prática e adaptação pelo estudante. As capturas são de uma aplicação local com dados fictícios.

O servidor de desenvolvimento e a API sem autenticação são adequados **somente para uso local**. Não insira informações pessoais ou confidenciais. Para disponibilizar o sistema a uma equipe real, seriam necessários autenticação, autorização, política de dados, backups e configuração de produção com HTTPS. O catálogo de categorias é fixo, a fila retorna até 250 registros e o arquivamento é lógico.

Licença do projeto: [MIT](LICENSE).
