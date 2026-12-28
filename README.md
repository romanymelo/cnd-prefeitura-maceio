# Certidões da Prefeitura de Maceió em lote

Lê CNPJs de uma planilha, emite a Certidão de Regularidade Fiscal de cada um no site da
prefeitura, salva os PDFs e gera um relatório em Excel.

## Instalação

Precisa de Python 3.12 e Google Chrome.

    python -m pip install -r requirements.txt

## Uso

    python emitir.py clientes.xlsx
    python emitir.py --teste          (usa as linhas "CNPJ1: ..." do .env)

A planilha precisa da coluna `CNPJ` na primeira linha da primeira aba. A coluna `Nome` é opcional.
O Chrome abre sozinho; não feche a janela. Para interromper, use Ctrl+C.

Tudo fica em `certidoes/AAAA-MM-DD/`: os PDFs e o `relatorio.xlsx`.

## Situações no relatório

| Situação | Significado |
|---|---|
| Negativa | Sem débito |
| Positiva com efeito de negativa | Tem débito, mas vale como negativa |
| Positiva | Tem débito: **não** comprova regularidade |
| Outra | Texto desconhecido; veja a Observação e o PDF |
| Erro | Não emitida; motivo na Observação |
| Não processado | O robô parou antes de chegar neste CNPJ |

"Sem cadastro no município" na Observação indica que o site não achou cadastro para o CNPJ.

## Comportamento

- Rodar de novo no mesmo dia pula o que já foi emitido e tenta o restante. Em outro dia, começa do zero.
- Pausa de 5 a 10 segundos entre CNPJs. Falha de comunicação: até 2 novas tentativas.
- Para após 5 falhas seguidas, bloqueio ou serviço indisponível. O robô não contorna bloqueios.
- Relatório aberto no Excel: o robô continua e, no fim, grava em `relatorio_HHMMSS.xlsx`.

## Limites

- CNPJ alfanumérico não é aceito pelo site.
- CNPJ com múltiplos vínculos pode ser recusado e exigir emissão manual.

## Desfazer

Nada é alterado fora da pasta `certidoes`. Para refazer um dia, apague a pasta dele.

## Testes

    python -m pytest -q

Não acessam o site. Precisam do Chromium do Playwright: `python -m playwright install chromium`.
