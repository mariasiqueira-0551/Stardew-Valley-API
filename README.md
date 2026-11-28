# API do Centro Comunitário — Stardew Valley

Trabalho final de **Programação para Internet** (UENP): criando e consumindo a sua própria API com Django.

**Tema:** um rastreador dos pacotes (*bundles*) do Centro Comunitário de Stardew Valley. O jogador vê os
itens que cada pacote pede, marca o que já **coletou** e o que já **entregou**, e acompanha o progresso de
cada pacote, de cada sala e do Centro Comunitário inteiro. O site não se conecta ao jogo: ele usa o próprio
banco de dados.

O recurso da API é o **item** (`/api/itens/`). Cada item pertence a um **pacote** (`Bundle`), e cada pacote
pertence a uma das seis salas: Sala de Artesanato, Despensa, Aquário, Sala da Caldeira, Quadro de Avisos e Cofre.

## Tecnologias

- Python 3.12 e Django 6.1 (views comuns + `JsonResponse`, sem Django REST Framework)
- SQLite (banco padrão do Django)
- HTML, CSS e JavaScript puro, com `fetch`

## Como rodar

1. `python -m venv venv`
2. `venv\Scripts\activate` (no Linux ou macOS: `source venv/bin/activate`)
3. `pip install -r requirements.txt`
4. `python manage.py migrate`
5. `python manage.py runserver`

Acesse **http://127.0.0.1:8000/** para a página e **http://127.0.0.1:8000/admin/** para o admin.

### Dados de teste

O arquivo **`db.sqlite3` foi enviado para o repositório** (opção do enunciado). Ele já tem os 30 pacotes,
os 129 itens do Centro Comunitário e o usuário do admin. Não é preciso cadastrar nada.

Para criar um banco novo do zero, apague o `db.sqlite3` e rode:

```
python manage.py migrate
python manage.py carregar_dados
python manage.py createsuperuser
```

O comando `carregar_dados` lê `tracker/data/centro_comunitario.json` e pode ser executado mais de uma vez:
ele não duplica pacotes nem itens e não apaga o progresso já marcado.

## Admin

Usuário: `admin`
Senha: `stardew123`

## Rotas da API

| Método | URL                | Descrição                    | Respostas     |
|--------|--------------------|------------------------------|---------------|
| GET    | /api/itens/        | Lista os itens               | 200           |
| POST   | /api/itens/        | Cadastra um item             | 201, 400      |
| GET    | /api/itens/<id>/   | Busca um item                | 200, 404      |
| PUT    | /api/itens/<id>/   | Altera um item               | 200, 400, 404 |
| DELETE | /api/itens/<id>/   | Exclui um item               | 204, 404      |
| GET    | /api/pacotes/      | Pacotes, salas e progresso (rota extra, só leitura) | 200 |

Métodos não aceitos em uma URL devolvem **405**. Todas as respostas são JSON (`JsonResponse`), exceto o
DELETE, que devolve **204** sem conteúdo. Os erros vêm no formato `{"erro": "mensagem"}`.

### Códigos de status

| Código | Quando acontece |
|--------|-----------------|
| 200 | Listagem, busca ou alteração feita |
| 201 | Item cadastrado |
| 204 | Item excluído (sem conteúdo) |
| 400 | JSON inválido, campo obrigatório faltando ou valor inválido |
| 404 | Não existe item com o id informado |
| 405 | Método não permitido naquela URL |

### Campos de um item

| Campo | Tipo | Obrigatório no POST | Observação |
|-------|------|---------------------|------------|
| `nome` | texto | sim | até 100 caracteres |
| `bundle` | número | sim | id de um pacote existente |
| `quantidade_necessaria` | número | sim | inteiro maior que zero |
| `qualidade` | texto | não | `normal` (padrão), `prata` ou `ouro` |
| `estacao` | texto | não | `Todas` (padrão) ou uma lista como `Primavera, Verão` |
| `localizacao` | texto | não | onde obter o item |
| `imagem` | texto | não | nome do arquivo em `tracker/static/tracker/images/items/` |
| `coletado` | true/false | não | o jogador já tem o item |
| `entregue` | true/false | não | o item já foi entregue no Centro Comunitário |

`coletado` e `entregue` são independentes: marcar um não altera o outro. Um item só conta como concluído
no progresso quando está **entregue**. No PUT, os campos não enviados mantêm o valor atual.

### Filtros do GET /api/itens/ (opcionais)

| Parâmetro | Valores |
|-----------|---------|
| `status` | `todos`, `pendentes` (não entregues), `coletados`, `entregues` |
| `busca` | parte do nome, ex.: `?busca=egg` |
| `estacao` | `Primavera`, `Verão`, `Outono` ou `Inverno` (itens de "Todas" sempre aparecem) |
| `categoria` | `crafts_room`, `pantry`, `fish_tank`, `boiler_room`, `bulletin_board`, `vault` |

Exemplo: `/api/itens/?status=pendentes&estacao=Inverno&categoria=fish_tank`

### Testando pelo console do navegador (F12)

```js
// POST: cadastra (201)
let r = await fetch("/api/itens/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nome: "Teste", bundle: 1, quantidade_necessaria: 2 })
});
console.log(r.status, await r.json());

// POST sem campo obrigatório (400)
r = await fetch("/api/itens/", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nome: "Teste" }) });
console.log(r.status, await r.json());

// PUT: marca como entregue (200) — troque 130 pelo id criado
r = await fetch("/api/itens/130/", { method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ entregue: true }) });
console.log(r.status, await r.json());

// DELETE (204) e DELETE de novo (404)
console.log((await fetch("/api/itens/130/", { method: "DELETE" })).status);
console.log((await fetch("/api/itens/130/", { method: "DELETE" })).status);
```

## A página

A página em `/` consome a API com `fetch` e funciona sem recarregar:

- **Listar:** pacotes e itens, agrupados por sala, com sprite, quantidade, qualidade, estação e onde obter.
- **Cadastrar:** formulário com a mensagem de erro da API quando falta um campo.
- **Alterar:** botões *Coletado* e *Entregue* em cada item (PUT) e edição completa pelo botão ✎.
- **Excluir:** botão ✕ em cada item (DELETE).
- **Progresso:** geral, por sala e por pacote, calculado no servidor (`/api/pacotes/`) e atualizado depois de cada operação.
- **Filtros:** todos, pendentes, coletados, entregues, busca por nome, estação e sala.

## Testes automatizados

```
python manage.py test tracker
```

São 16 testes cobrindo as cinco rotas, os códigos 200/201/204/400/404/405, a independência entre
coletado e entregue, o cálculo do progresso e a carga inicial sem duplicação.

## Organização do código

```
config/                       configurações e URLs do projeto
tracker/
  models.py                   models Bundle (pacote) e Item
  views.py                    rotas da API e view da página
  urls.py                     rotas do app
  admin.py                    admin dos pacotes e itens
  tests.py                    testes automatizados
  data/centro_comunitario.json   dados dos pacotes e itens
  management/commands/carregar_dados.py   carga inicial
  templates/tracker/index.html
  static/tracker/css|js|fonts|images
```

## Fontes e créditos

- **Dados dos pacotes:** itens, quantidades, estações e locais vieram de
  [kihashi/stardew_community_checklist](https://github.com/kihashi/stardew_community_checklist) (MIT),
  traduzidos para o português; recompensas e regras "X de Y" foram cruzadas com
  [chiefpansancolt/stardew-valley-data](https://github.com/chiefpansancolt/stardew-valley-data) (MIT).
  Referência principal do jogo: [Stardew Valley Wiki — Bundles](https://stardewvalleywiki.com/Bundles)
  (CC BY-NC-SA 3.0). Só os pacotes padrão do jogo base (sem pacotes remixados e sem mods).
- **Sprites dos itens e pacotes:** Stardew Valley © ConcernedApe, obtidos de
  [chiefpansancolt/stardew-valley-data](https://github.com/chiefpansancolt/stardew-valley-data).
  Usados aqui em um projeto acadêmico, sem fins comerciais.
- **Fontes:** [Press Start 2P](https://fonts.google.com/specimen/Press+Start+2P) e
  [VT323](https://fonts.google.com/specimen/VT323), licença SIL Open Font License (arquivos em `tracker/static/tracker/fonts/`).

Este projeto não é afiliado a ConcernedApe nem à Stardew Valley Wiki.
