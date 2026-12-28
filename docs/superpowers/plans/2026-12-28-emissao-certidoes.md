# Emissão de Certidões de Maceió — Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Comando que lê CNPJs de um Excel, emite as certidões no site da prefeitura, salva os PDFs e gera um relatório.

**Architecture:** Quatro módulos pequenos (entrada, certidão, site, relatório) e um `emitir.py` com o laço e a linha de comando. O laço recebe a função de emissão por parâmetro, para ser testado sem acessar o site.

**Tech Stack:** Python 3.12, Playwright 1.59 (Chrome instalado), openpyxl, pdfplumber, pytest.

**Spec:** `docs/superpowers/specs/2026-12-28-emissao-certidoes-design.md`

## Global Constraints

- Um CNPJ por vez, Chrome visível, pausa aleatória de 5 a 10 segundos entre consultas.
- Até 2 novas tentativas por falha de comunicação; parar após 5 falhas seguidas (CNPJs, não tentativas).
- Bloqueio (HTTP 403 ou 429) ou botão desabilitado pelo site: parar. Nunca alterar `X-Automacao-Score` nem disfarçar o navegador.
- Saída em `certidoes/AAAA-MM-DD/`, data do início da execução.
- Nenhum CNPJ ou nome real em código, teste, log de commit ou documentação. Fictício padrão: `11222333000181`.
- Testes automáticos não acessam o site. Mensagens e nomes em português.

## Review Focus

1. Relatório aberto no Excel durante a execução (o Windows bloqueia a gravação): avisar e continuar, regravando no CNPJ seguinte; no fim, gravar em `relatorio_HHMMSS.xlsx`. → Tarefa 3
2. Cabeçalho ` cnpj ` com espaço ou minúsculas, e linhas vazias no meio: aceitar e ignorar as vazias. → Tarefa 1
3. Planilha sem coluna CNPJ ou inexistente: mensagem clara, sem traceback e sem abrir o navegador. → Tarefas 1 e 5
4. Duas listas diferentes no mesmo dia: o relatório mantém as linhas da primeira. → Tarefa 5
5. Ctrl+C no meio: relatório salvo com o restante como "Não processado". → Tarefa 5

---

### Tarefa 1: Entrada (R1, R2, R10)

**Files:** Create `requirements.txt` (versões instaladas de playwright, openpyxl, pdfplumber, pytest), `entrada.py`; Test `tests/test_entrada.py`; Create `conftest.py` vazio na raiz.

**Interfaces — Produces:**
- `@dataclass Empresa(cnpj: str, nome: str = "", erro: str = "")`
- `class ErroEntrada(Exception)`
- `normalizar_cnpj(valor) -> tuple[str, str]` → (cnpj, erro)
- `ler_excel(caminho) -> list[Empresa]`; `ler_env(caminho) -> list[Empresa]`; ambas sem repetidos.

- [x] **Passo 1: testes que falham**

```python
@pytest.mark.parametrize("valor,esperado", [
    ("11.222.333/0001-81", ("11222333000181", "")),
    (11222333000181, ("11222333000181", "")),
    (11222333000181.0, ("11222333000181", "")),
    (191, ("00000000000191", "")),              # zeros perdidos pelo Excel
    ("11222333000182", ("11222333000182", "CNPJ inválido")),
    ("00000000000000", ("00000000000000", "CNPJ inválido")),
    ("12ABC34501DE35", ("12ABC34501DE35", "CNPJ alfanumérico: não aceito pelo site")),
])
def test_normalizar(valor, esperado): assert normalizar_cnpj(valor) == esperado
```
  `test_ler_excel`: cabeçalhos ` cnpj ` e `NOME`, linha vazia no meio e um repetido → 2 empresas, na ordem, com nome.
  `test_sem_coluna_cnpj` e `test_arquivo_inexistente`: `pytest.raises(ErroEntrada)`.
  `test_ler_env`: `CNPJ1: 11222333000181` → 1 empresa; linhas que não começam com `CNPJ` são ignoradas.

- [x] **Passo 2:** `python -m pytest tests/test_entrada.py -q` → falha (módulo não existe).
- [x] **Passo 3:** implementar `entrada.py`. Conferir dígitos por módulo 11; `ler_excel` usa a primeira aba.
- [x] **Passo 4:** mesmo comando → tudo passa.
- [x] **Passo 5:** commit `feat: leitura e validação dos CNPJs`.

### Tarefa 2: Leitura da certidão (R4, R5)

**Files:** Create `certidao.py`; Test `tests/test_certidao.py`.

**Interfaces — Produces:**
- `classificar(tipo: str) -> str` → `"Negativa" | "Positiva" | "Positiva com efeito de negativa" | "Outra"`
- `extrair_dados(texto: str) -> dict` com `emissao`, `validade` (dd/mm/aaaa) e `codigo`; ausente = `""`
- `conferir_pdf(conteudo: bytes, cnpj: str) -> str` → texto do PDF; `class PdfInvalido(Exception)` se não começa com `%PDF-` ou o CNPJ não está no texto.

- [x] **Passo 1: testes que falham**

```python
@pytest.mark.parametrize("tipo,esperado", [
    ("CERTIDAO POSITIVA CONTRIBUINTE GERAL", "Positiva"),
    ("CERTIDAO NEGATIVA CONTRIBUINTE GERAL", "Negativa"),
    ("Certidão Positiva com Efeito de Negativa", "Positiva com efeito de negativa"),
    ("CERTIDAO DE BAIXA", "Outra"), ("", "Outra"),
])
def test_classificar(tipo, esperado): assert classificar(tipo) == esperado
```
  `test_extrair_dados`: `"MACEIÓ (MCZ), 28 de Dezembro de 2026\nVálida até: 28/03/2027\nCódigo de autenticidade: ABC123"` → `28/12/2026`, `28/03/2027`, `ABC123`.
  `test_conferir_pdf`: com `pdfplumber.open` substituído por monkeypatch, aceita texto com `11.222.333/0001-81`; `PdfInvalido` para outro CNPJ e para `b"<html>"`.

- [x] **Passo 2:** `python -m pytest tests/test_certidao.py -q` → falha.
- [x] **Passo 3:** implementar. "Positiva com efeito de negativa" = contém POSITIVA e NEGATIVA. Comparar CNPJ só por dígitos.
- [x] **Passo 4:** mesmo comando → passa.
- [x] **Passo 5:** commit `feat: classificação e conferência da certidão`.

### Tarefa 3: Relatório (R7)

**Files:** Create `relatorio.py`; Test `tests/test_relatorio.py`.

**Interfaces — Produces:**
- `@dataclass Linha(nome, cnpj, situacao, numero, emissao, validade, codigo, arquivo, observacao)`, todos `str`, padrão `""`
- `salvar(caminho: Path, linhas: list[Linha]) -> bool` → `False` se o arquivo estiver bloqueado (`PermissionError`)
- `salvar_final(caminho: Path, linhas) -> Path` → grava em `relatorio_HHMMSS.xlsx` se bloqueado
- `carregar(caminho: Path) -> list[Linha]` → `[]` se não existe

- [x] **Passo 1: testes que falham:** ida e volta `salvar`/`carregar` com CNPJ `00000000000191` preservado como texto; cabeçalhos exatos `Nome, CNPJ, Situação, Número, Emissão, Validade, Código de autenticidade, Arquivo, Observação`; linha `Positiva` com preenchimento diferente da `Negativa`; `PermissionError` simulado em `Workbook.save` → `salvar` devolve `False` e `salvar_final` devolve outro caminho existente.
- [x] **Passo 2:** `python -m pytest tests/test_relatorio.py -q` → falha.
- [x] **Passo 3:** implementar. Cores: Positiva vermelho claro; Negativa e Positiva com efeito de negativa verde claro; demais amarelo claro.
- [x] **Passo 4:** mesmo comando → passa.
- [x] **Passo 5:** commit `feat: relatório em Excel`.

### Tarefa 4: Navegação no site (R3, R5, R8)

**Files:** Create `site_maceio.py`, `tests/pagina.html` (cópia mínima do formulário e do fluxo JS da página real, com o reenvio "inexistente"); Test `tests/test_site.py`.

**Interfaces — Produces:**
- `@dataclass Resposta(tipo: str, numero: str, pdf: bytes, inexistente: bool)`
- `class FalhaComunicacao(Exception)`, `class Recusa(Exception)`, `class SiteIndisponivel(Exception)`
- `emitir(page, cnpj: str) -> Resposta`

- [x] **Passo 1: testes que falham**, com Chromium headless e `page.route` atendendo todas as URLs localmente (rota não prevista = `abort`):
  - sucesso → `Resposta` com tipo, número, bytes do PDF e `inexistente=False`
  - primeira resposta com "inexistente", segunda com sucesso → `inexistente=True`
  - `resposta: "1"` com mensagem → `Recusa` com a mensagem
  - HTTP 500 ou JSON inválido → `FalhaComunicacao`
  - HTTP 403 e 429 → `SiteIndisponivel`
  - `conexao.php` indicando sobrecarga (botão desabilitado) → `SiteIndisponivel`
- [x] **Passo 2:** `python -m pytest tests/test_site.py -q` → falha.
- [x] **Passo 3:** implementar. Recarregar a página a cada CNPJ (renova o token), aguardar `conexao.php`, preencher, clicar e ler a resposta de `dedipe.php`; aceitar os `alert()`; limite de 60 s por espera; erros do Playwright viram `FalhaComunicacao`. PDF baixado com `page.request.get`, só de host terminado em `.maceio.al.gov.br`.
- [x] **Passo 4:** mesmo comando → passa.
- [x] **Passo 5:** commit `feat: emissão pelo navegador`.

### Tarefa 5: Laço e comando (R1, R6, R8, R9)

**Files:** Create `emitir.py`, `README.md`; Test `tests/test_emitir.py`.

**Interfaces — Consumes:** tudo o que as tarefas 1 a 4 produzem.
**Produces:** `processar(empresas, pasta: Path, emitir_cnpj: Callable[[str], Resposta], pausar: Callable[[], None]) -> list[Linha]`; `main(argv) -> int` (0 = lista concluída, 1 = interrompida ou erro de entrada).

- [x] **Passo 1: testes que falham**, com `emitir_cnpj` falso e `conferir_pdf` substituído:
  - sucesso → arquivo `11222333000181_POSITIVA.pdf` e linha completa
  - `inexistente=True` → observação contém "Sem cadastro no município"
  - tipo desconhecido → situação "Outra" e texto original na observação
  - CNPJ com erro de entrada → situação "Erro", `emitir_cnpj` não é chamado
  - `FalhaComunicacao` 2 vezes e depois sucesso → 3 chamadas, emitida
  - `Recusa` → 1 chamada, situação "Erro", mensagem na observação
  - `PdfInvalido` → situação "Erro", nenhum PDF gravado
  - 5 CNPJs seguidos com `FalhaComunicacao` numa lista de 7 → 15 chamadas, os 2 últimos "Não processado"
  - `SiteIndisponivel` ou `KeyboardInterrupt` no 2º de 3 → 1º mantido, 2º e 3º "Não processado", relatório salvo
  - segunda execução no mesmo dia → pula quem tem situação de certidão e PDF existente, tenta os demais
  - outra lista no mesmo dia → linhas anteriores mantidas
  - `main(["naoexiste.xlsx"])` → 1, sem abrir o navegador
- [x] **Passo 2:** `python -m pytest tests/test_emitir.py -q` → falha.
- [x] **Passo 3:** implementar. Situação no nome do arquivo: `NEGATIVA`, `POSITIVA`, `POSITIVA_EFEITO_NEGATIVA`, `OUTRA`. Progresso no terminal: `[3/50] CNPJ — situação`. Resumo final por situação e caminho do relatório.
- [x] **Passo 4:** `python -m pytest -q` → toda a suíte passa.
- [x] **Passo 5:** README com instalação, uso, colunas do relatório, limites conhecidos e como desfazer (apagar a pasta do dia). Commit `feat: comando de emissão em lote`.

### Tarefa 6: Verificação real

- [x] **Passo 1:** `python emitir.py --teste` → 5 linhas no relatório; cada certidão com PDF e CNPJ conferidos.
- [x] **Passo 2:** repetir o comando → nenhum CNPJ já emitido é consultado de novo.
- [x] **Passo 3:** registrar na spec os textos de `tipo` novos, sem dados de clientes. Se algum contrariar R5, corrigir com teste.
- [x] **Passo 4:** `git status --ignored` → `.env` e `certidoes/` ignorados. Montar a tabela requisito x implementação x teste.
- [x] **Passo 5:** commit `docs: resultado da verificação real`.
