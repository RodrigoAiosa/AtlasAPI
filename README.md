# API Atlas

Diretório de APIs públicas e gratuitas, com consultas prontas para Power BI. Feito em Python e publicado na Vercel.

**Acesse:** https://atlasapi-delta.vercel.app/

O catálogo local combina fontes públicas de APIs e especificações OpenAPI, com meta de até 10.000 registros únicos após deduplicação. O total real aparece no topo do site e varia conforme a disponibilidade e a atualização das fontes. A busca opcional do APIs.io consulta resultados externos sem copiar o roster inteiro; esses resultados não entram no contador local.

## Como o projeto funciona

O site é uma página única (`index.html`) que conversa com funções Python na pasta `api/`, publicadas pela Vercel. As funções usam os módulos de lógica (`catalog.py`, `kits.py`, `kits_extra.py`, `kits_ibge.py`, `montador.py`, `projeto_python.py`, `i18n.py`). O site tem quatro abas: Catálogo de APIs, Kits Power BI, Montador de Projeto e Gerador Python.

## O que o site oferece

### Catálogo de APIs

- Busca global por nome, descrição, categoria e autenticação, em português e em inglês.
- Navegação por categoria, com a quantidade de APIs em cada uma.
- Cartões em grade com descrição, autenticação, HTTPS, CORS e link para a documentação.
- Resultados paginados de 24 em 24.
- Busca opcional sob demanda no diretório APIs.io, exibida separadamente; o catálogo local não replica seu roster completo nem infla o contador. Os registros externos podem corresponder a APIs pagas, autenticadas ou apenas a especificações.
- Script Python pronto, recolhido no próprio cartão, para os endereços que devolvem JSON direto e sem autenticação (fonte awesome-json-datasets).

### Pergunta → Projeto (lógica pronta, ainda sem aba no site)

A pessoa escreve uma pergunta de negócio, como "Os estados com mais desemprego são os de menor renda? Como isso mudou desde 2020?", e recebe o projeto do Power BI montado para respondê-la:

- os kits que respondem à pergunta, escolhidos por palavras-chave (desemprego, renda, inflação, PIB, safra, rebanho, clima, câmbio, países…);
- as opções citadas, como produto agrícola, rebanho, cidade, moedas e países;
- o período citado ("desde 2020", "entre 2018 e 2023", "últimos 5 anos", "em 2024") aplicado aos kits que têm período;
- uma página "Sua pergunta", com a pergunta no título, os cartões principais e os gráficos dos kits escolhidos, além das páginas do Montador.

As regras ficam em `pergunta.py` e não usam IA. A aba existia na versão antiga em Streamlit, que foi retirada; para voltar ao site, ela precisa de uma função em `api/` e de uma aba no `index.html`.

### Kits Power BI

36 kits de APIs; a maioria não exige cadastro nem chave. Os kits com limites específicos os explicam junto aos parâmetros. Em cada kit a pessoa ajusta os parâmetros (período, cidade, moeda, produto, assunto) e recebe:

- a consulta em **Power Query (M)**, com colunas nomeadas e tipadas, no formato `RelativePath` que o Power BI Service aceita na atualização agendada;
- o mesmo resultado em **Python** (`requests` + `pandas`);
- uma **prévia dos dados**, com download em CSV;
- o papel da tabela no modelo (fato ou dimensão), ideias de visuais e medidas DAX iniciais;
- como combinar os dados com uma base criada no [BI Data Generator](https://bi-data-generator.vercel.app/).

| Tema | Kits | Fonte |
|---|---|---|
| Economia do Brasil | Selic, IPCA e dólar | Banco Central (SGS) |
| | IPCA: inflação mensal · INPC: inflação mensal · PIB trimestral do Brasil · Vendas do comércio varejista · Produção industrial | IBGE (SIDRA) |
| Trabalho e renda | Taxa de desemprego por UF · Rendimento médio do trabalho | IBGE (SIDRA) |
| Municípios | Municípios do Brasil · População por município · Censo 2022: população, área e densidade · PIB dos municípios · Taxa de alfabetização por município · Renda per capita por município (Censo 2022) | IBGE |
| Agronegócio | Produção agrícola por UF · Rebanhos por UF | IBGE (SIDRA) |
| Calendário e clima | Feriados nacionais · Clima histórico · Previsão do tempo para até 16 dias · Qualidade do ar | BrasilAPI · Open-Meteo |
| Política | Deputados federais | Câmara dos Deputados |
| Internacional | Câmbio diário · Indicadores de países · Países · Terremotos no mundo · Indicadores globais por país | Frankfurter · Banco Mundial · USGS |
| Mercado financeiro | Expectativas de mercado (Focus) · Séries do Ipeadata · Criptomoedas em reais | Banco Central (Olinda) · Ipea · Mercado Bitcoin |
| Mundo | Feriados no mundo · Our World in Data | Nager.Date · Our World in Data |
| Conhecimento e pesquisa | Livros por assunto · Publicações científicas por assunto · Visualizações de artigos da Wikipédia | Open Library · Crossref · Wikimedia |
| Diretórios e tecnologia | Cervejarias por país · Repositórios públicos do GitHub | Open Brewery DB · GitHub REST API |

Os kits por município usam o código IBGE do município (`municipio_id`) e se relacionam entre si por ele.

As consultas ao Banco Central (kits Selic, IPCA e dólar e Expectativas de mercado) enviam um cabeçalho `User-Agent` de navegador. Sem ele, o Banco Central redireciona o Power Query para `http://www.bcb.gov.br/` e a consulta falha com erro 404.

### Montador de Projeto

Junta vários kits em um projeto do Power BI (`.pbip`) pronto para abrir. A pessoa escolhe os kits e baixa um `.zip` com:

- uma consulta em Power Query por tabela;
- a tabela calendário (`dCalendario`) e as dimensões compartilhadas de municípios (`dCenso2022`) e de UFs (`dUF`, com sigla e região, ligada também à `dCenso2022`), incluídas quando necessárias;
- os relacionamentos entre as chaves em comum (`data`, `municipio_id`, `uf_id`, `pais_iso3`, `pais_iso2`); os indicadores de países, o Our World in Data e os feriados no mundo se ligam à dimensão `dPais` quando o kit Países está no projeto;
- as medidas DAX de cada kit, inclusive as que só fazem sentido quando dois kits estão juntos, como PIB per capita, reunidas na tabela `Medidas` em pastas por tema e, dentro delas, subpastas por kit;
- uma página de relatório por kit, com cartões, gráficos e tabelas iniciais, mais uma página de resumo; quando o projeto tem dados por estado ou município, o resumo traz também o mapa dos estados e um filtro por região;
- uma capa com o título do projeto, os números do modelo, as páginas agrupadas por tema e as fontes dos dados;
- um design por tema: cada página tem cabeçalho, cor de destaque e fundo próprios do tema do kit (economia, trabalho e renda, municípios, agronegócio, calendário e clima, internacional, conhecimento e pesquisa); com mais de seis temas, a capa organiza os blocos em quatro por linha;
- as consultas em `.pq`, os scripts em Python e as medidas em `.dax`, para reaproveitar em outro arquivo.

Participam 34 dos 36 kits; ficam fora "Municípios do Brasil" e "Deputados federais", cujas colunas vêm direto da API, sem nomes fixos.

### Gerador Python

**Projeto Python.** A mesma escolha de kits do Montador, mas o download é um projeto Python completo (`AtlasPython.zip`), pronto para rodar:

- `coletores/`: um módulo por kit, com a função `coletar()` que devolve um DataFrame (os parâmetros escolhidos no site ficam no início da função);
- `main.py`: roda todos os coletores e salva cada tabela em `dados/`, em CSV ou num Excel com uma aba por tabela (`--tabelas`, `--formato csv excel`, `--saida`, `--listar`); uma API fora do ar não interrompe as outras;
- `config.py`, `README.md`, `requirements.txt`, `requirements-dev.txt`, `pyproject.toml` e `.gitignore`;
- `tests/`: testes com pytest, um de estrutura (sem internet) e um de integração por tabela (`pytest -m integracao`).

Aqui entram todos os kits, inclusive os que ficam fora do Montador (Municípios do Brasil e Deputados federais). A lógica fica em `projeto_python.py`.

**Script para um endpoint qualquer.** Para as demais APIs do catálogo: cole a URL de um endpoint que devolve JSON e receba o script em `requests` + `pandas`, com opção de chave de API no cabeçalho ou na URL.

### Experiência de uso no site

O site da Vercel segue sete leis de usabilidade:

- **Jakob** (o que as pessoas já conhecem): abas fixas no topo ao rolar, `/` leva à busca e `Esc` limpa, filtros com botão "✕".
- **Fitts** (alvos grandes e perto): fora do catálogo o topo encolhe; botão grande "Copiar código"; barra fixa com o botão de baixar no Montador.
- **Hick** (menos opções de cada vez): 12 categorias mais populares primeiro, com a lista completa a um clique; kits agrupados por tema na lista e no Montador.
- **Miller** (blocos menores): grupos por tema com contagem de kits marcados e total selecionado sempre à vista.
- **Postel** (tolerante com a entrada): busca por várias palavras em qualquer ordem e sem acentos; o Gerador Python completa o `https://`; o kit vai para o Montador com os mesmos parâmetros.
- **Pico-final** (bom fim de tarefa): ao copiar, um aviso diz onde colar; ao baixar o projeto, aparecem os próximos passos.
- **Estética-usabilidade**: atualização sem piscar a tela, foco visível no teclado e rodapé com links úteis.

## Idiomas

A interface está em português e em inglês, com seletor no topo. O idioma inicial é escolhido nesta ordem:

1. `?lang=pt` ou `?lang=en` na URL, útil para compartilhar o link já no idioma certo;
2. idioma do navegador;
3. país de acesso, pelo cabeçalho de país do provedor (`X-Vercel-IP-Country` na Vercel, `CF-IPCountry` na Cloudflare);
4. inglês.

O que é traduzido:

- **Interface:** todos os textos ficam em `i18n.py`.
- **Catálogo:** categorias e descrições das APIs são traduzidas pelo `catalog_pt.json`, que usa o texto original como chave. APIs novas, ou com a descrição alterada na origem, aparecem em inglês até entrarem nesse arquivo. O `catalog_en.json` faz o caminho inverso para a fonte que vem em português.
- **Kits:** o original fica em português (`kits.py`, `kits_extra.py` e `kits_ibge.py`) e a versão em inglês em `kits_i18n.py` e `kits_ibge.py`.

O código gerado pelos kits usa nomes de tabelas e colunas em português nos dois idiomas.

## Fontes do catálogo

O catálogo é montado ao vivo a partir de dez fontes públicas, com cache de 30 minutos e limite de 10.000 registros após deduplicação.

| Fonte | Papel |
|---|---|
| [public-apis/public-apis](https://github.com/public-apis/public-apis) | Fonte principal |
| [marcelscruz/public-apis](https://github.com/marcelscruz/public-apis) | APIs que a principal não tem |
| [public-api-lists/public-api-lists](https://github.com/public-api-lists/public-api-lists) | APIs que as anteriores não têm |
| [IF-TI/APIs-PublicasBrasil](https://github.com/IF-TI/APIs-PublicasBrasil) | APIs brasileiras |
| [n0shake/Public-APIs](https://github.com/n0shake/Public-APIs) | APIs de grandes empresas |
| [APIs-guru/graphql-apis](https://github.com/APIs-guru/graphql-apis) | APIs em GraphQL |
| [jdorfman/awesome-json-datasets](https://github.com/jdorfman/awesome-json-datasets) | Endereços que devolvem JSON sem autenticação |
| [dspinellis/awesome-rest-apis](https://github.com/dspinellis/awesome-rest-apis) | APIs REST abertas, sem cadastro ou pagamento, organizadas por tema |
| [APIs-guru/openapi-directory](https://github.com/APIs-guru/openapi-directory) | Diretório de definições OpenAPI; metadados lidos pela [API pública do projeto](https://apis.guru/api-doc/) |
| [API Directory](https://www.apidirectory.dev/) | Catálogo curado e índice amplo de especificações; a seleção é limitada e deduplicada para manter o site leve |

Como as fontes são unidas (`catalog.py`):

- A fonte principal entra inteira. As demais só acrescentam o que é novo, na ordem da tabela.
- É duplicata o item com o mesmo nome, o mesmo endereço ou, na maioria das fontes, o mesmo domínio de outro já listado. Fontes que reúnem vários serviços no mesmo host, como os conjuntos de dados e o diretório OpenAPI, podem manter APIs distintas do mesmo domínio.
- As categorias de cada fonte são convertidas para as do site.
- O leitor do API Directory percorre registros candidatos, conserva nome, descrição e URL documentada e limita a resposta final a 10.000 entradas após a deduplicação.
- Itens de conteúdo adulto são descartados.
- Se uma fonte extra ficar fora do ar, o site continua com as demais e mostra um aviso.

Os diretórios APIs.guru e API Directory incluem APIs e especificações documentadas; algumas podem exigir cadastro ou pagamento, e uma especificação não garante que o serviço esteja ativo ou que tenha endpoint público sem autenticação. Seus links apontam para as especificações OpenAPI, não necessariamente para endpoints de dados prontos para consulta. Quando a definição não informa autenticação, o cartão mostra "Não informado". Confira a documentação e o endpoint antes de usar o Gerador Python.

Algumas fontes não informam autenticação, HTTPS ou CORS; nesses cartões o campo aparece como "Não informado". Essas informações podem mudar e devem ser confirmadas na documentação de cada API.

## Robô diário de APIs

Todo dia às 00:43 (Brasília) o cron-job.org dispara o GitHub Actions, que roda o `robo/robo_apis.py` (workflow `.github/workflows/robo-apis.yml`). A regra é ter o máximo de APIs que funcionam:

1. **Procura muito:** lê as fontes de `robo/fontes.json`, nesta ordem: as propostas (pull requests) abertas nos repositórios public-apis e public-api-lists, onde APIs novas são sugeridas todo dia; outras listas no mesmo formato; e o **Wikidata**, com os itens que têm "endereço da API" (propriedade P6269) e não foram encerrados. Do Wikidata ficam de fora os endereços `api.php` (milhares de wikis), e as APIs entram com autenticação "não informada", porque o Wikidata não traz essa informação.
2. **Só gratuitas e sem chave:** fica com as APIs de autenticação "No" que o catálogo ainda não tem (no Wikidata, as de autenticação não informada, que precisam passar no teste do link).
3. **Testa como um navegador:** abre o link com cabeçalhos de navegador comum, porque muitos sites recusam quem se identifica como robô. Até 3.000 por dia, 30 ao mesmo tempo; o resto fica para o dia seguinte.
4. **Tenta de novo:** site sem resposta ganha mais uma tentativa depois de 3 segundos; 429 e erros 5xx ganham mais duas, depois de 5 e 20 segundos.
5. **Só entra com HTTP 200.** Isso garante que o link abre, não que a API funcione: o link costuma ser a documentação. Uma API recusada fica guardada em `dados/robo_recusadas.json` (link, motivo, data e quantas vezes foi recusada) e só volta a ser testada depois de 7 dias; até lá conta como "em espera".
6. **Reconfere toda semana:** as APIs que o robô já adicionou são testadas de novo a cada 7 dias. Uma falha só deixa a API no catálogo e anota; duas seguidas tiram a API do catálogo.
7. **Registra** em `dados/robo_log.csv` as etapas, cada API adicionada ou removida e um resumo das recusadas por motivo, e grava as APIs aprovadas em `dados/apis_robo.json`, que o catálogo lê como a primeira fonte extra.
8. **Guarda o histórico** em `dados/robo_historico.csv`, uma linha por execução: `data_hora_brasilia` (horário de Brasília), `execucao`, `num_api_anterior` e `num_api_atual` (tamanho do catálogo antes e depois), `variacao`, `adicionadas`, `recusadas`, `em_espera`, `adiadas`, `removidas`, `total_robo` e `fontes_fora_do_ar`. Esse arquivo é separado do log para não se perder quando o log for limpo.
9. **Marca a hora:** grava `dados/ultima_atualizacao.json` com a data e a hora da execução e quantas APIs entraram. O site mostra essa informação abaixo dos números do topo, no fuso e no formato de quem visita.

O robô faz o commit no próprio repositório, e a Vercel publica o site atualizado. O disparo vem do cron-job.org (chamada à API do GitHub com um token que só pode rodar os workflows deste repositório), porque o agendamento do próprio GitHub chegava com até 20 horas de atraso. Para rodar na hora, abra **Actions → Robô diário de APIs → Run workflow**; dá para mudar o limite do dia ali. Para incluir outra lista ou outro repositório de propostas, acrescente um item em `robo/fontes.json`.

Colunas do log: `data_hora_brasilia` (horário de Brasília), `execucao`, `etapa` (inicio, fonte, reconferencia, candidata, fim), `fonte`, `nome`, `url`, `categoria`, `autenticacao`, `status_http`, `resultado`, `detalhe`.

Valores de `resultado`: `adicionada`; `recusada_status_<código>` e `recusada_sem_resposta` (uma linha por motivo, com a quantidade); `em_espera`; `adiada_limite_diario`; na reconferência, `mantidas` (resumo), `falhou_uma_vez` e `removida`.

## Saúde das APIs (teste semanal)

Todo domingo às 03:37 (Brasília) o workflow `.github/workflows/saude-apis.yml` roda o `robo/saude_apis.py`, que abre o link de **todas** as APIs do catálogo, com o mesmo teste de navegador e as mesmas novas tentativas do robô diário. Quem falha ganha um segundo teste no fim da execução. O resultado vai para `dados/saude_apis.json`, e um resumo de cada semana para `dados/saude_historico.csv` (`data_hora_brasilia`, `testadas`, `online`, `fora`, `incerto`, `minutos`, `fontes_fora_do_ar`).

- **Online:** o link respondeu 2xx. O site mostra o selo verde "Online".
- **Fora do ar:** 404, 410, erro de servidor (5xx) ou site sem resposta. O site mostra o selo vermelho "Fora do ar" e, por padrão, esconde essas APIs; o visitante pode desmarcar "Esconder APIs fora do ar" (a escolha fica guardada no navegador). Fora do ar em **dois testes semanais seguidos**, a API sai do catálogo do site; se o link voltar a responder num teste seguinte, ela volta sozinha.
- **Sem confirmação:** o site respondeu, mas recusou o teste (401, 403, 405, 429). Muitos sites bloqueiam robôs, então essas ficam sem selo.

Para rodar na hora: **Actions → Saúde das APIs → Run workflow**.

## Telemetria

O site registra o uso de forma anônima (visitas, abas, buscas, APIs abertas, kits, códigos copiados, downloads e erros) e grava em CSV na pasta [`telemetria/`](telemetria/README.md), atualizada todo dia. Sem IP, nome ou e-mail; quem usa "Do Not Track" não é registrado.

## Estrutura do projeto

```text
├── index.html          Site publicado na Vercel: página única que conversa com a pasta api/
├── api/                Funções da Vercel: catálogo, configuração, código, prévia, projeto e script
├── web_api.py          Ponte entre as funções da Vercel e os módulos de lógica
├── vercel.json         Configuração das funções da Vercel
├── pyproject.toml      Dependências das funções da Vercel
├── servidor_local.py   Roda o site no computador, como na Vercel
├── robo/               Robô diário de APIs e a lista de fontes que ele lê
├── dados/              APIs encontradas pelo robô e o log das execuções (.csv)
├── catalog.py          Leitura e união das fontes do catálogo
├── catalog_pt.json     Tradução de categorias e descrições para o português
├── catalog_en.json     Tradução para o inglês das descrições que vêm em português
├── kits.py             Kits Power BI e gerador de scripts Python
├── kits_extra.py       Kits de Focus, Ipeadata, Mercado Bitcoin, Nager.Date e Our World in Data
├── kits_ibge.py        Kits do IBGE, gerados a partir da descrição de cada tabela do SIDRA
├── kits_i18n.py        Tradução dos kits para o inglês
├── pergunta.py         Pergunta → Projeto: lê a pergunta e escolhe kits, opções e período
├── montador.py         Montador de Projeto: gera o projeto Power BI (.pbip) a partir dos kits
├── i18n.py             Textos da interface e detecção de idioma
└── .github/workflows/  Verificação automática a cada push e pull request
```

## Executar no computador

Requer Python 3.12 ou mais novo.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS ou Linux
pip install "pandas>=2.0" "requests>=2.31"
python servidor_local.py
```

Depois abra http://localhost:8000. O site precisa de internet para baixar o catálogo e para a prévia dos kits.

## Publicação na Vercel

O repositório está ligado à Vercel pelo GitHub:

- **Merge na `main`:** a Vercel publica o site em produção automaticamente, em poucos minutos.
- **Pull request:** a Vercel gera uma prévia com endereço próprio, sem mexer no site publicado; o link aparece no próprio PR.
- O resultado de cada publicação aparece no GitHub, ao lado do commit (selo da Vercel).

As funções ficam na pasta `api/`, com os limites de tempo definidos em `vercel.json` e as dependências em `pyproject.toml`. A página é o `index.html`.

O workflow `.github/workflows/validate.yml` valida a sintaxe Python, os IDs dos kits, a inclusão dos novos kits no Montador, o parser da fonte API Directory e o limite de 10.000 registros.

## Como ampliar

**Novo kit do IBGE.** Acrescente uma chamada a `_kit(...)` em `kits_ibge.py` com o caminho da consulta no SIDRA, o nível territorial (`municipio`, `uf` ou `brasil`), o tipo de período (`ano`, `mes` ou `trimestre`) e as medidas. O Power Query e o Python são gerados a partir disso. Inclua a tradução em `KITS_EN`, no mesmo arquivo.

**Novo kit de outra API.** Acrescente um item à lista `KITS` em `kits_extra.py`, com os modelos de código em M e em Python. Os parâmetros entram como marcadores no formato `«NOME»`. Inclua a tradução em `kits_i18n.py`. Para o kit entrar no Montador, acrescente em `montador.py` o esquema das colunas (`ESQUEMAS`), os visuais (`VISUAIS`) e o tema (`TEMA_DO_KIT`); para a aba Pergunta → Projeto, as palavras-chave em `pergunta.py`.

**Nova fonte do catálogo.** Acrescente um item a `EXTRAS` em `catalog.py`. Se o formato for diferente dos existentes, escreva um leitor e registre-o em `PARSERS`.

**Novo idioma.** Inclua o código em `SUPPORTED` e as traduções em `STRINGS`, no `i18n.py`; crie o `catalog_<idioma>.json`; e acrescente os textos dos kits em `kits_i18n.py`.

## Créditos

O catálogo existe graças ao trabalho das comunidades que mantêm as fontes listadas em "Fontes do catálogo". Os dados dos kits vêm de IBGE, Banco Central do Brasil, Ipea, Câmara dos Deputados, BrasilAPI, Open-Meteo, Frankfurter, Banco Mundial, USGS, Mercado Bitcoin, Nager.Date, Our World in Data (licença CC BY), Open Library e Crossref.


## API HTTP (Vercel)

O site publicado usa uma API HTTP serverless na pasta `api/`, publicada pela Vercel. Ela expõe o catálogo, a configuração dos kits Power BI, a geração de consultas e scripts, a prévia dos dados e a montagem de projetos. Os endpoints não exigem autenticação.

Defina `BASE_URL` como o domínio do site, sem a barra final:

```bash
export BASE_URL="https://atlasapi-delta.vercel.app"
```

Os exemplos abaixo usam `curl` e pressupõem que o deployment está ativo. Para chamadas `POST`, envie JSON com `Content-Type: application/json`. Os campos `lang` aceitam `pt` ou `en`; quando omitidos, é usada a configuração padrão da aplicação. O corpo das requisições tem limite de 200 KB.

### `GET /api/config`

Retorna os idiomas disponíveis, textos da interface, APIs em destaque, definição completa dos kits e seus parâmetros. Use `lang=pt` ou `lang=en`. Com `lang=auto` (padrão), o idioma é detectado pelos cabeçalhos da requisição.

```bash
curl "$BASE_URL/api/config?lang=pt"
```

A resposta inclui `lang`, `idiomas`, `textos`, `destaques`, `kits`, `bdg` e `padrao_montador`. Cada kit contém seu `id`, descrição, fonte, colunas, parâmetros e a indicação `montavel`. Consulte esta resposta para descobrir os IDs de kit e os parâmetros aceitos em `valores` — por exemplo, os parâmetros do kit `bcb` incluem `SERIE`, `DATA_INICIAL` e `DATA_FINAL`.

### `GET /api/catalogo`

Retorna o catálogo unificado de APIs. O parâmetro opcional `lang` aceita `pt` ou `en`.

```bash
curl "$BASE_URL/api/catalogo?lang=pt"
```

A resposta tem a forma `{"apis": [...], "aviso": "..."}`. Cada item pode incluir `n` (nome), `u` (URL), `c` (categoria), `d` (descrição), `a` (autenticação), `h` (HTTPS), `o` (CORS) e, quando disponível, `s` (script Python). Os campos `d0` e `c0` preservam a descrição e categoria originais quando foram traduzidas. Se uma fonte adicional estiver indisponível, `aviso` informa a falha parcial; uma falha ao carregar a fonte principal retorna status HTTP 503 e um objeto com `erro`, `dica` e `apis`.

### `POST /api/codigo`

Gera os códigos Power Query (M) e Python de um kit a partir dos parâmetros informados.

```bash
curl -X POST "$BASE_URL/api/codigo" \
  -H "Content-Type: application/json" \
  -d '{
    "kit": "bcb",
    "valores": {
      "SERIE": 432,
      "DATA_INICIAL": "2024-01-01",
      "DATA_FINAL": "2024-12-31"
    },
    "lang": "pt"
  }'
```

`kit` é o ID do kit, `valores` é um objeto cujas chaves são definidas pelos parâmetros retornados em `/api/config`, e `lang` é opcional. A resposta de sucesso contém `m` (consulta Power Query) e `python` (script Python). Em caso de erro de validação, a resposta pode conter `erro`; kit desconhecido ou payload malformado pode resultar em HTTP 400.

### `POST /api/previa`

Executa o script Python gerado para um kit e retorna uma prévia dos dados. A execução consulta a API externa de origem do kit, portanto depende da disponibilidade dessa fonte.

```bash
curl -X POST "$BASE_URL/api/previa" \
  -H "Content-Type: application/json" \
  -d '{
    "kit": "bcb",
    "valores": {
      "SERIE": 432,
      "DATA_INICIAL": "2024-01-01",
      "DATA_FINAL": "2024-01-31"
    },
    "lang": "pt"
  }'
```

A resposta de sucesso contém `resumo`, `colunas`, `linhas`, `csv` e `arquivo`. A tabela é limitada a 200 linhas em `linhas`; `csv` contém o CSV completo somente quando ele não ultrapassa 8 MB, caso contrário é `null`. Se a API externa falhar, a resposta traz `falha` e `detalhe`. Erros de validação retornam `erro`; kit desconhecido pode resultar em HTTP 400.

### `POST /api/projeto`

Gera um resumo do modelo do projeto Power BI ou, com `baixar: true`, baixa o projeto compactado em ZIP. `kits` é uma lista de objetos com `id` e, opcionalmente, `valores`. No máximo 30 escolhas válidas são consideradas. `titulo` é opcional e limitado a 60 caracteres; `lang` também é opcional.

Para obter o resumo JSON:

```bash
curl -X POST "$BASE_URL/api/projeto" \
  -H "Content-Type: application/json" \
  -d '{
    "titulo": "Indicadores econômicos",
    "kits": [
      {
        "id": "bcb",
        "valores": {
          "SERIE": 433,
          "DATA_INICIAL": "2024-01-01",
          "DATA_FINAL": "2024-12-31"
        }
      }
    ],
    "lang": "pt"
  }'
```

O resumo contém `tabelas`, `relacionamentos`, `medidas`, `paginas` e `avisos`. Para baixar o ZIP, acrescente `"baixar": true` ao mesmo corpo. A resposta será `application/zip`, com o nome do projeto no header `Content-Disposition`; use `curl -o projeto.zip` para salvar o arquivo. Erros de montagem retornam HTTP 400 com `{"erro": "..."}`.

```bash
curl -X POST "$BASE_URL/api/projeto" \
  -H "Content-Type: application/json" \
  -o projeto.zip \
  -d '{"titulo":"Indicadores econômicos","kits":[{"id":"bcb","valores":{"SERIE":433,"DATA_INICIAL":"2024-01-01","DATA_FINAL":"2024-12-31"}}],"baixar":true,"lang":"pt"}'
```

### `POST /api/projeto_python`

Mesmo corpo do `/api/projeto` (até 40 escolhas; aceita todos os kits). Sem `baixar`, devolve `tabelas`, `arquivos` e `requisitos` do projeto Python; com `"baixar": true`, devolve o `AtlasPython.zip`.

```bash
curl -X POST "$BASE_URL/api/projeto_python" \
  -H "Content-Type: application/json" \
  -o AtlasPython.zip \
  -d '{"titulo":"Inflação e clima","kits":[{"id":"ipca"},{"id":"clima"}],"baixar":true,"lang":"pt"}'
```

### `POST /api/script`

Gera um script Python genérico para consultar um endpoint JSON. Este endpoint gera o código, mas não executa a consulta.

```bash
curl -X POST "$BASE_URL/api/script" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://api.example.com/v1/items",
    "caminho": "data.items",
    "autenticacao": "header",
    "nome_chave": "X-API-Key",
    "csv": true,
    "lang": "pt"
  }'
```

Campos: `url` (URL do endpoint), `caminho` (caminho opcional até a lista/objeto de dados no JSON), `autenticacao` (`none`, `header` ou `query`), `nome_chave` (nome do cabeçalho ou parâmetro de query da chave) e `csv` (se o script gerado deve incluir exportação CSV). A resposta de sucesso contém `codigo`; se a URL ou as opções forem inválidas, pode conter `erro`.

### Cache e implantação

`/api/config` e `/api/catalogo` usam cache na borda para respostas com idioma explícito; o catálogo tem cache de borda de 30 minutos e a configuração, de 24 horas. A configuração com `lang=auto` não é armazenada em cache compartilhado. Respostas de geração e downloads não são armazenados em cache. Os endpoints são atualizados a cada merge na `main` (veja "Publicação na Vercel").
