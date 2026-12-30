import threading
import time

import pytest
from openpyxl import Workbook

from interface import Tela, centro, estimar
from relatorio import Linha

A, B = "11222333000181", "00000000000191"


@pytest.fixture
def planilha(tmp_path):
    wb = Workbook()
    for linha in (["CNPJ"], [A], [B], ["123"]):
        wb.active.append(linha)
    wb.save(tmp_path / "clientes.xlsx")
    return tmp_path / "clientes.xlsx"


@pytest.fixture
def abrir(tmp_path):
    telas = []

    def _abrir(executar=None):
        tela = Tela(executar=executar, pasta_do_dia=lambda: tmp_path / "dia")
        tela.withdraw()
        telas.append(tela)
        return tela

    yield _abrir
    for tela in telas:
        if not tela.fechada:
            tela.destroy()


def esperar(tela, condicao):
    fim = time.monotonic() + 5
    while not condicao():
        assert time.monotonic() < fim, "a tela não chegou ao estado esperado"
        tela.update()
        time.sleep(0.01)


def texto(widget):
    return widget.cget("text")


def numeros(tela):
    return {nome: texto(rotulo) for nome, rotulo in tela.contagens.items()}


def test_planilha_valida(abrir, planilha):
    tela = abrir()
    assert tela.botao.cget("state") == "disabled"
    tela.carregar(planilha)
    assert texto(tela.arquivo) == "clientes.xlsx"
    assert texto(tela.detalhe) == "3 CNPJs · 1 inválido"
    assert tela.botao.cget("state") == "normal"


def test_planilha_com_problema(abrir, planilha, tmp_path):
    tela = abrir()
    tela.carregar(planilha)
    ruim = tmp_path / "ruim.xlsx"
    Workbook().save(ruim)
    tela.carregar(ruim)
    assert "coluna CNPJ" in texto(tela.mensagem)
    assert tela.botao.cget("state") == "disabled"


def test_emissao_completa(abrir, planilha, tmp_path):
    liberar = threading.Event()
    relatorio = tmp_path / "relatorio.xlsx"

    def executar(empresas, ao_avancar, **_):
        ao_avancar(1, 2, Linha(cnpj=A, situacao="Negativa"))
        liberar.wait(5)
        ao_avancar(2, 2, Linha(cnpj=B, situacao="Positiva"))
        return [Linha(cnpj=A, situacao="Negativa"), Linha(cnpj=B, situacao="Positiva"),
                Linha(cnpj="123", situacao="Erro")], relatorio

    tela = abrir(executar)
    tela.carregar(planilha)
    tela.acionar()
    esperar(tela, lambda: "1 de 2" in texto(tela.andamento))
    assert texto(tela.botao) == "Parar"
    assert tela.botao_planilha.cget("state") == "disabled"
    assert numeros(tela)["Negativa"] == "1"
    liberar.set()
    esperar(tela, lambda: not tela.emitindo)
    assert numeros(tela) == {"Negativa": "1", "Positiva com efeito de negativa": "0",
                             "Negativa (sem cadastro)": "0", "Positiva": "1", "Demais": "1"}
    assert texto(tela.botao) == "Emitir certidões"
    assert tela.botao_relatorio.cget("state") == "normal"
    assert tela.relatorio == relatorio


def executar_ate_parar(empresas, deve_parar, pausar, ao_parar, **_):
    while not deve_parar():
        pausar()
    ao_parar("Interrompido por você.")
    return [Linha(cnpj=A, situacao="Não processado")], None


def test_parar_interrompe_a_pausa(abrir, planilha):
    tela = abrir(executar_ate_parar)
    tela.carregar(planilha)
    tela.acionar()
    esperar(tela, lambda: tela.emitindo)
    inicio = time.monotonic()
    tela.acionar()
    esperar(tela, lambda: not tela.emitindo)
    assert time.monotonic() - inicio < 2          # não espera os 5 a 10 segundos
    assert "Interrompido" in texto(tela.mensagem)


def test_fechar_durante_a_emissao(abrir, planilha):
    tela = abrir(executar_ate_parar)
    tela.carregar(planilha)
    tela.acionar()
    tela.fechar()
    assert not tela.fechada
    esperar(tela, lambda: tela.fechada)


def test_bloqueio_aparece_em_vermelho(abrir, planilha):
    def executar(empresas, ao_avancar, ao_parar, **_):
        ao_avancar(1, 2, Linha(cnpj=A, situacao="Negativa"))
        ao_parar("Parei: O site bloqueou o acesso (HTTP 403).")
        return [Linha(cnpj=A, situacao="Não processado")], None

    tela = abrir(executar)
    tela.carregar(planilha)
    tela.acionar()
    esperar(tela, lambda: not tela.emitindo)
    assert "bloqueou" in texto(tela.mensagem)
    assert tela.mensagem.cget("text_color") == "#F27C6B"
    assert texto(tela.andamento) == "1 de 2"      # sem estimativa depois de parar


def test_erro_inesperado_nao_trava_a_tela(abrir, planilha):
    def executar(empresas, **_):
        raise RuntimeError("Chrome não encontrado\ndetalhes")

    tela = abrir(executar)
    tela.carregar(planilha)
    tela.acionar()
    esperar(tela, lambda: not tela.emitindo)
    assert texto(tela.mensagem) == "Erro: Chrome não encontrado"
    assert tela.botao.cget("state") == "normal"


@pytest.mark.parametrize("segundos,feitos,total,esperado", [
    (10, 1, 2, "faltam menos de 1 min"),
    (100, 10, 40, "faltam cerca de 5 min"),
    (100, 10, 10, ""),
])
def test_estimar(segundos, feitos, total, esperado):
    assert estimar(segundos, feitos, total) == esperado


@pytest.mark.parametrize("area,esperado", [
    ((0, 0, 1920, 1040), (660, 220)),
    ((-1920, 0, 0, 1040), (-1260, 220)),       # monitor à esquerda do principal
    ((0, 0, 1000, 500), (200, 0)),             # tela baixa: a barra de título continua visível
])
def test_centro(area, esperado):
    assert centro(area, 600, 600) == esperado


def test_link_do_whatsapp(abrir, monkeypatch):
    abertos = []
    monkeypatch.setattr("interface.webbrowser.open", abertos.append)
    tela = abrir()
    tela.whatsapp._label.event_generate("<Button-1>")  # o texto, onde o clique cai
    tela.update()
    assert abertos == ["https://wa.me/5582998017293?text="
                       "Ol%C3%A1%21%20Vim%20pelo%20programa%20Certid%C3%B5es%20de%20Macei%C3%B3."]
