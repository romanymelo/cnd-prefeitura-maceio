# Emissão em lote da Certidão de Regularidade Fiscal de Maceió

Status: aprovada em 28/12/2026

## Objetivo
Emitir as certidões de uma lista de CNPJs em Excel, salvar os PDFs e gerar um relatório
com a situação de cada empresa, sem consulta manual uma a uma.

- **Uso:** uma pessoa, por comando, no próprio computador.
- **Fora do escopo:** tela, agendamento, envio por e-mail, CPF, inscrição imobiliária e mercantil.
- **Não pode acontecer:** certidão atribuída ao CNPJ errado, positiva apresentada como
  regular, CNPJ da lista ausente do relatório, ou tentativa de burlar bloqueio do site.

## Abordagens
- **A. Navegador automatizado, Python + Playwright (escolhida):** usa a página como uma pessoa;
  mais lento, porém resiste melhor a mudanças internas do site.
- **B. Chamadas HTTP diretas:** mais rápido, mas quebra com mais facilidade e tem maior chance de bloqueio.

## Como o site funciona (verificado em 28/12/2026 com uma emissão real)
- Página: `https://www.online.maceio.al.gov.br/n/guias/certidao2.php`. Campo `#inscr`, botão `#btn-submit`.
- Ao abrir, consulta `conexao.php`; se sobrecarregado, desabilita o botão.
- A emissão responde JSON de `/n/ws/dedipe.php`: `resposta` ("0" = sucesso), `mensagem`,
  `arquivo` (URL do PDF), `numero`, `tipo`, `inscricao`.
- `tipo` observado: `CERTIDAO POSITIVA CONTRIBUINTE GERAL`. Negativas também foram
  emitidas e classificadas corretamente. Em 30/12/2026 foi vista
  `CERTIDAO POSITIVA EFEITO NEGATIVA CONTRIBUINTE GERAL`. Para CNPJ sem cadastro, a primeira resposta é
  "Número Cadastro inexistente" e o reenvio devolve `CERTIDÃO CADASTRO INEXISTENTE`. Esse PDF é uma
  "certidão negativa de débitos para cadastro inexistente", sem razão social e com validade de 30 dias
  no caso visto.
- O site pode devolver uma certidão ainda válida emitida antes, com a data e a validade originais.
- Falhas aparecem em `alert()`. Se a mensagem contém "inexistente", a página reenvia
  sozinha o pedido com `inexistente: "1"`.
- O PDF tem texto extraível: nome, CNPJ, tipo, emissão, validade e código de autenticidade.
- A página envia um cabeçalho `X-Automacao-Score`. O robô não o altera.

## Requisitos
- **R1 Entrada:** `python emitir.py clientes.xlsx`. Primeira aba, coluna `CNPJ` obrigatória e
  `Nome` opcional. Com `--teste`, lê os CNPJs do `.env` (`CNPJ1: ...`).
- **R2 Validação:** remove pontuação, repõe zeros à esquerda perdidos pelo Excel e confere os
  dígitos. Inválido vai para o relatório sem consulta. Repetido é consultado uma vez.
  CNPJ alfanumérico é marcado "não aceito pelo site", pois a página descarta as letras.
- **R3 Emissão:** Chrome minimizado (T7 da spec da tela), um CNPJ por vez, pausa aleatória de 5 a 10 segundos.
  O modo invisível (headless) foi testado em 30/12/2026 e o site respondeu HTTP 403; não será disfarçado.
- **R4 Conferência:** só conta como emitida se o arquivo for PDF e contiver o CNPJ pedido.
- **R5 Situação:** Negativa, Positiva, Positiva com efeito de negativa, Negativa (sem cadastro), ou Outra (com o texto
  original). "Positiva com efeito de negativa" é testada antes das demais. O resultado do
  reenvio "inexistente" recebe a marca "Sem cadastro no município".
- **R6 Arquivos:** `certidoes/AAAA-MM-DD/NOME_CNPJ_SITUACAO.pdf`, com a data de início da execução.
  NOME vem da planilha; se vazio, da razão social impressa no PDF (que também preenche o relatório).
  Caracteres proibidos no Windows são trocados por espaço e o nome é limitado a 80 caracteres.
- **R7 Relatório:** `certidoes/AAAA-MM-DD/relatorio.xlsx`, salvo após cada CNPJ: Nome, CNPJ,
  Situação, Número, Emissão, Validade, Código de autenticidade, Arquivo, Observação.
- **R8 Falhas:** até 2 novas tentativas em falha de comunicação. Recusa do site com mensagem
  não é repetida e vai para Observação. Após 5 falhas de comunicação seguidas, bloqueio ou
  serviço indisponível, o robô para, avisa e marca o restante como "Não processado".
- **R9 Retomada:** ao rodar de novo no mesmo dia, pula os já emitidos e tenta os demais.
- **R10 Volume:** sem limite de linhas.

## Regra fiscal
- Base legal: CTN (Lei 5.172/1966), arts. 205 (certidão negativa) e 206 (positiva com efeito de negativa).
- Norma municipal: a definir. O robô não calcula validade; copia a impressa no PDF
  (na certidão observada, 90 dias).
- Positiva comum não comprova regularidade e deve ficar destacada no relatório.

## Segurança e LGPD
`.env`, planilhas, PDFs e relatórios ficam fora do Git. Testes automáticos usam CNPJs fictícios.

## Testes
- Automáticos, sem acessar o site: R2, R4, R5, R7, R8 e R9, com respostas simuladas.
- Real: os 5 CNPJs do `.env`, conferindo PDF e relatório.

## Ambiguidades e respostas
1. Origem e volume da lista? Excel, sem limite (usuário).
2. Quem usa? Só o usuário, por enquanto (usuário).
3. Navegador ou chamadas diretas? Navegador (usuário).
4. Pausas, tentativas, parada após 5 falhas, nomes de arquivo e colunas: propostas do Claude, aprovadas pelo usuário.
