"""Emite em lote a Certidão de Regularidade Fiscal de Maceió.

Uso: python emitir.py clientes.xlsx
     python emitir.py --teste      (CNPJs do arquivo .env)
"""
import argparse
import random
import re
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

import site_maceio
from certidao import PdfInvalido, classificar, conferir_pdf, extrair_dados, extrair_nome
from entrada import ErroEntrada, ler_env, ler_excel
from relatorio import Linha, carregar, salvar, salvar_final
from site_maceio import FalhaComunicacao, Recusa, SiteIndisponivel


def raiz():
    """Pasta do programa; no executável, a pasta onde está o .exe."""
    return Path(sys.executable if getattr(sys, "frozen", False) else __file__).parent


RAIZ = raiz()
TENTATIVAS = 3
PAUSA = (5, 10)  # segundos
MAX_FALHAS_SEGUIDAS = 5
NAO_PROCESSADO = "Não processado"
SUFIXOS = {"Negativa": "NEGATIVA", "Positiva": "POSITIVA",
           "Positiva com efeito de negativa": "POSITIVA_EFEITO_NEGATIVA",
           "Negativa (sem cadastro)": "NEGATIVA_SEM_CADASTRO", "Outra": "OUTRA"}


def _nome_arquivo(linha, situacao):
    nome = " ".join(re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", linha.nome).split())[:80].rstrip(" .")
    return "_".join(filter(None, [nome, linha.cnpj, SUFIXOS[situacao]])) + ".pdf"


def _preencher(linha, resposta, pasta):
    texto = conferir_pdf(resposta.pdf, linha.cnpj)
    situacao = classificar(resposta.tipo)
    linha.nome = linha.nome or extrair_nome(texto)
    arquivo = _nome_arquivo(linha, situacao)
    (pasta / arquivo).write_bytes(resposta.pdf)
    observacoes = []
    if resposta.inexistente:
        observacoes.append("Sem cadastro no município")
    if situacao == "Outra":
        observacoes.append(f"Texto do site: {resposta.tipo}")
    linha.situacao, linha.numero, linha.arquivo = situacao, resposta.numero, arquivo
    linha.observacao = "; ".join(observacoes)
    dados = extrair_dados(texto)
    linha.emissao, linha.validade, linha.codigo = dados["emissao"], dados["validade"], dados["codigo"]


def _emitir_com_tentativas(cnpj, emitir_cnpj, pausar, deve_parar):
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            return emitir_cnpj(cnpj)
        except FalhaComunicacao:
            if tentativa == TENTATIVAS or deve_parar():
                raise
            pausar()


def _anteriores(pasta):
    relatorios = sorted(pasta.glob("relatorio*.xlsx"), key=lambda p: p.stat().st_mtime)
    return carregar(relatorios[-1]) if relatorios else []


def _emitida(linha, pasta):
    return bool(linha) and linha.situacao in SUFIXOS and (pasta / linha.arquivo).is_file()


def ja_emitidas(empresas, pasta):
    """Linhas do relatório do dia que não serão consultadas de novo."""
    linhas = {l.cnpj: l for l in _anteriores(pasta)}
    return [linhas[e.cnpj] for e in empresas if _emitida(linhas.get(e.cnpj), pasta)]


def _mostrar_avanco(feitos, total, linha):
    print(f"[{feitos}/{total}] {linha.cnpj} — {linha.situacao} {linha.observacao}".rstrip())


def processar(empresas, pasta, emitir_cnpj, pausar, ao_avancar=_mostrar_avanco,
              avisar=print, ao_parar=print, deve_parar=lambda: False):
    pasta.mkdir(parents=True, exist_ok=True)
    relatorio = pasta / "relatorio.xlsx"
    linhas = {l.cnpj: l for l in _anteriores(pasta)}
    pendentes = []
    for e in empresas:
        if _emitida(linhas.get(e.cnpj), pasta):
            continue
        if e.erro:
            linhas[e.cnpj] = Linha(e.nome, e.cnpj, "Erro", observacao=e.erro)
        else:
            linhas[e.cnpj] = Linha(e.nome, e.cnpj, NAO_PROCESSADO)
            pendentes.append(linhas[e.cnpj])

    falhas = 0
    try:
        for i, linha in enumerate(pendentes, 1):
            if i > 1:
                pausar()
            if deve_parar():
                raise KeyboardInterrupt
            try:
                resposta = _emitir_com_tentativas(linha.cnpj, emitir_cnpj, pausar, deve_parar)
                _preencher(linha, resposta, pasta)
                falhas = 0
            except FalhaComunicacao as e:
                linha.situacao, linha.observacao = "Erro", str(e)
                falhas += 1
            except (Recusa, PdfInvalido) as e:
                linha.situacao, linha.observacao = "Erro", str(e)
                falhas = 0
            ao_avancar(i, len(pendentes), linha)
            if not salvar(relatorio, list(linhas.values())):
                avisar("Aviso: relatório aberto no Excel; tento gravar de novo no próximo CNPJ.")
            if falhas == MAX_FALHAS_SEGUIDAS:
                ao_parar(f"Parei: {falhas} falhas de comunicação seguidas.")
                break
    except SiteIndisponivel as e:
        ao_parar(f"Parei: {e}.")
    except KeyboardInterrupt:
        ao_parar("Interrompido por você.")
    finally:
        salvar(relatorio, list(linhas.values()))
    return list(linhas.values())


def pasta_do_dia():
    return RAIZ / "certidoes" / f"{date.today():%Y-%m-%d}"


def executar(empresas, pausar, **avisos):
    """Emite a lista pelo navegador. Devolve as linhas da lista e o caminho do relatório."""
    pasta = pasta_do_dia()
    with sync_playwright() as p:
        navegador, page = site_maceio.abrir_navegador(p)
        linhas = processar(empresas, pasta, lambda cnpj: site_maceio.emitir(page, cnpj),
                           pausar, **avisos)
        navegador.close()
    caminho = salvar_final(pasta / "relatorio.xlsx", linhas)
    da_lista = {e.cnpj for e in empresas}
    return [l for l in linhas if l.cnpj in da_lista], caminho


def main(argv=None):
    parser = argparse.ArgumentParser(description="Emite certidões da Prefeitura de Maceió em lote.")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("planilha", nargs="?", help="arquivo .xlsx com a coluna CNPJ")
    grupo.add_argument("--teste", action="store_true", help="usa os CNPJs do arquivo .env")
    args = parser.parse_args(argv)
    try:
        empresas = ler_env(RAIZ / ".env") if args.teste else ler_excel(args.planilha)
    except ErroEntrada as e:
        print(e)
        return 1
    if not empresas:
        print("Nenhum CNPJ encontrado na lista.")
        return 1

    linhas, caminho = executar(empresas, lambda: time.sleep(random.uniform(*PAUSA)))
    resumo = Counter(l.situacao for l in linhas)
    print("\nResumo: " + ", ".join(f"{s}: {n}" for s, n in resumo.items()))
    print(f"Relatório: {caminho}")
    return 1 if NAO_PROCESSADO in resumo else 0


if __name__ == "__main__":
    sys.exit(main())
