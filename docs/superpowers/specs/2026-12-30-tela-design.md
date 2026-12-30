# Tela para emissão de certidões

Status: aprovado em 30/12/2026. Complementa `2026-12-28-emissao-certidoes-design.md`.

## Objetivo
Escolher a planilha e emitir as certidões sem usar o terminal. Uso de uma pessoa, no próprio computador.

**Fora do escopo:** lista de empresas na tela, consulta a dias anteriores, avisos de vencimento,
edição da planilha e agendamento.

## Abordagens
- **A. customtkinter (escolhida):** mesma biblioteca e visual do Ajustador SPED; abre com dois cliques em
  `Abrir Certidões.bat` (neste Windows, `.pyw` não está associado ao Python).
- **B. Página local no navegador:** exigiria servidor e outra janela de navegador, sem ganho aqui.

## Tela
Cores, fontes, cartões e botão âmbar do Ajustador SPED. Janela de 600 x 615 px, sem redimensionar, aberta
no centro do monitor em que está o mouse, descontada a barra de tarefas.

    Certidões de Maceió   CNPJ
    Emite a certidão de regularidade fiscal de cada empresa da planilha.
    ┌ clientes.xlsx                         [Trocar planilha] ┐
    └ 32 CNPJs · 1 inválido · 5 já emitidas hoje              ┘
    ┌ Negativa                                             12 ┐
    │ Positiva com efeito de negativa                       2 │
    │ Negativa (sem cadastro)                               1 │
    │ Positiva                                              3 │
    └ Erro, outra ou não processado                         0 ┘
    [ barra de progresso ]  18 de 26 · faltam cerca de 1 min
    [               Emitir certidões / Parar               ]
    mensagem de situação      [Abrir relatório] [Abrir pasta]

## Requisitos
- **T1:** escolher `.xlsx`; mostrar total de CNPJs, inválidos e já emitidos hoje. Planilha com problema
  mostra a mensagem existente e mantém "Emitir" desabilitado.
- **T2:** durante a emissão, a tela não trava: contagem, progresso e estimativa mudam a cada CNPJ.
- **T3:** "Parar" conclui o CNPJ atual, salva o relatório e marca o restante como "Não processado".
- **T4:** fechar a janela durante a emissão equivale a "Parar" e fecha quando o CNPJ atual terminar.
- **T5:** bloqueio, site indisponível ou 5 falhas seguidas aparecem em vermelho na mensagem.
- **T6:** ao terminar, liberar "Abrir relatório" e "Abrir pasta". Os arquivos ficam onde já ficam hoje.
- **T7:** o Chrome abre minimizado, na tela e no comando (muda a R3). Testado em 30/12/2026: o site
  aceitou. Nada do que o navegador envia é alterado. Se o site passar a recusar, volta a abrir normal.
- **T9:** executável único para Windows (PyInstaller), pedido em 30/12/2026. Usa o Chrome instalado e
  grava `certidoes/` na pasta do `.exe`. Distribuído em Releases, em repositório público.
- **T10:** link discreto "Falar no WhatsApp" no rodapé, com mensagem pronta. Número público, autorizado
  pelo autor.
- **T8:** o comando `python emitir.py` continua funcionando como antes.

## Plano
1. **Núcleo** (`emitir.py`): `processar` aceita `ao_avancar(feitos, total, linha)`, `deve_parar()` e
   informa o motivo da parada; função `executar(empresas, ...)` com o navegador, usada pelo comando e
   pela tela. → verificar: testes novos de T3, T5 e T8 falham e passam; suíte completa.
2. **Chrome minimizado** (`site_maceio.py`): `abrir_navegador(playwright)`. → verificar: teste e uma emissão real.
3. **Tela** (`interface.py`, aberta por `tela.pyw`): emissão em segundo plano, com mensagens por fila. → verificar: testes de T1 a T6
   com emissor falso; captura da janela vazia, em andamento, concluída e com erro.
4. **Entrega:** emissão real pela tela com os CNPJs de teste, README com a imagem, ficha e tabela
   requisito x implementação x teste.
