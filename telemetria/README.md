# Telemetria do API Atlas

Uso anônimo do site, em CSV, para abrir no Power BI ou no Excel. Os CSVs são refeitos todo dia às 00:43 (Brasília), junto com o robô de APIs, a partir dos lotes guardados em `brutos/`. Datas e horas no horário de Brasília.

## Tabelas

| Arquivo | Uma linha por | Para que serve |
|---|---|---|
| `sessoes.csv` | visita | origem (site, etiquetas utm), dispositivo, duração, abas vistas e totais da visita |
| `eventos.csv` | evento | tudo o que aconteceu, na ordem |
| `buscas.csv` | busca no catálogo | termos mais buscados e buscas sem resultado |
| `cliques_api.csv` | API aberta | APIs e categorias que mais interessam |
| `kits.csv` | ação em um kit | kits abertos, códigos copiados, kits marcados no Montador |
| `downloads.csv` | arquivo baixado | projetos Power BI e Python baixados, com os kits |
| `erros.csv` | erro no navegador | problemas para corrigir |
| `resumo_diario.csv` | dia | visitantes, visitas e totais do dia |
| `dicionario.csv` | coluna | o que significa cada coluna |

Todas as tabelas se ligam pela coluna `sessao_id` (e `sessoes.csv` também por `visitante_id`).

## Como funciona

1. O site junta os eventos da visita e envia em lote para `/api/telemetria` quando a pessoa sai ou troca de aba do navegador.
2. A função no Vercel limpa o lote e grava um arquivo novo em `brutos/AAAA-MM-DD/` pela API do GitHub. Commits só nessa pasta não geram nova publicação no Vercel.
3. Todo dia, `robo/telemetria.py` junta os lotes (sem repetir eventos) e reescreve os CSVs.

## Privacidade

Nada que identifique a pessoa: sem IP, nome, e-mail ou cabeçalhos. `visitante_id` e `sessao_id` são códigos aleatórios gerados no navegador. Quem usa "Do Not Track" ou "Global Privacy Control" não é registrado. Os termos de busca são gravados como digitados (até 60 caracteres).

## Para ligar

A função precisa da variável `TELEMETRIA_GITHUB_TOKEN` no Vercel (Settings → Environment Variables): um token "fine-grained" com acesso só a `RodrigoAiosa/AtlasAPI` e permissão **Contents: Read and write**. Sem ela, os lotes são aceitos e descartados.
