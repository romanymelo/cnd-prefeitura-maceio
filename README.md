# Certidões da Prefeitura de Maceió em lote

Lê CNPJs de uma planilha, emite a Certidão de Regularidade Fiscal de cada um no site da
prefeitura, salva os PDFs e gera um relatório em Excel.

## Instalação

Precisa de Python 3.12 e Google Chrome.

    python -m pip install -r requirements.txt

## Uso pela tela

![Tela do programa](docs/tela.png)

1. Dê dois cliques em `Abrir Certidões.bat`.
2. Clique em **Escolher planilha** e selecione o `.xlsx` com os CNPJs.
3. Clique em **Emitir certidões**. O Chrome abre minimizado na barra de tarefas; não o feche.
4. No fim, use **Abrir relatório** ou **Abrir pasta**.

**Parar**, ou fechar a janela durante a emissão, conclui o CNPJ atual e salva o relatório antes de sair.

## Uso pelo terminal

    python emitir.py clientes.xlsx
    python emitir.py --teste          (usa as linhas "CNPJ1: ..." do .env)

A planilha precisa da coluna `CNPJ` na primeira linha da primeira aba. A coluna `Nome` é opcional.
O Chrome abre minimizado; não feche a janela. Para interromper, use Ctrl+C.

Tudo fica em `certidoes/AAAA-MM-DD/`: os PDFs e o `relatorio.xlsx`.

Os PDFs se chamam `NOME_CNPJ_SITUACAO.pdf`. O nome vem da coluna `Nome`; se estiver vazia, o robô
usa a razão social impressa na certidão.

## Primeiro teste

1. Crie `clientes.xlsx` na pasta do projeto, com as colunas `CNPJ` e `Nome` e poucos CNPJs.
2. Feche a planilha, abra a tela, escolha o arquivo e clique em **Emitir certidões**.
3. Acompanhe na tela: cada CNPJ leva cerca de 10 segundos.
4. Abra o `relatorio.xlsx` na pasta do dia e compare algumas linhas com os PDFs.
5. Escolha a mesma planilha e emita de novo: nada deve ser consultado outra vez.

Na primeira lista grande, comece com 20 a 30 CNPJs: não se sabe se o site limita o volume.

## Situações no relatório

| Situação | Significado |
|---|---|
| Negativa | Sem débito |
| Positiva com efeito de negativa | Tem débito, mas vale como negativa |
| Positiva | Tem débito: **não** comprova regularidade |
| Negativa (sem cadastro) | Sem débito porque o CNPJ não tem cadastro em Maceió; em amarelo, para você conferir |
| Outra | Texto desconhecido; veja a Observação e o PDF |
| Erro | Não emitida; motivo na Observação |
| Não processado | O robô parou antes de chegar neste CNPJ |

A certidão de CNPJ sem cadastro não traz a razão social: preencha a coluna `Nome` para o arquivo sair
com o nome da empresa. A validade também é menor (30 dias no caso visto).

## Comportamento

- Rodar de novo no mesmo dia pula o que já foi emitido e tenta o restante. Em outro dia, começa do zero.
- Pausa de 5 a 10 segundos entre CNPJs. Falha de comunicação: até 2 novas tentativas.
- Para após 5 falhas seguidas, bloqueio ou serviço indisponível. O robô não contorna bloqueios.
- Relatório aberto no Excel: o robô continua e, no fim, grava em `relatorio_HHMMSS.xlsx`.

## Limites

- O site recusa o Chrome invisível (HTTP 403); por isso ele abre minimizado.
- CNPJ alfanumérico não é aceito pelo site.
- A validade nem sempre conta a partir de hoje: o site pode devolver uma certidão ainda válida,
  emitida antes. Use a coluna Validade.
- CNPJ com múltiplos vínculos pode ser recusado e exigir emissão manual.

## Problemas comuns

| Problema | O que fazer |
|---|---|
| "Sem acesso ao arquivo" | Feche a planilha no Excel e rode de novo |
| "A primeira linha da planilha precisa ter uma coluna CNPJ" | Corrija o título da coluna |
| "Serviço indisponível" | Tente mais tarde; o site sugere após as 16h |
| "O site bloqueou o acesso" | Espere e rode de novo depois, com uma lista menor |
| Chrome fechado sem querer | Clique em Parar (ou Ctrl+C no terminal) e emita de novo; o que foi emitido fica salvo |
| Erro ao abrir o relatório após queda de energia | Apague só o `relatorio.xlsx` do dia; as certidões serão pedidas de novo |

## Dados de clientes

O `.env`, as planilhas e a pasta `certidoes/` ficam só no computador, fora do Git. Não os envie ao GitHub.

## Desfazer

Nada é alterado fora da pasta `certidoes`. Para refazer um dia, apague a pasta dele.

## Testes

    python -m pytest -q

Não acessam o site. Precisam do Chromium do Playwright: `python -m playwright install chromium`.
