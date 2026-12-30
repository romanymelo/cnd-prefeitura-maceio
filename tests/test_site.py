import json
import subprocess
import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

import site_maceio
from site_maceio import FalhaComunicacao, Recusa, Resposta, SiteIndisponivel, emitir

CNPJ = "11222333000181"
TIPO = "CERTIDAO NEGATIVA CONTRIBUINTE GERAL"
OK = (200, json.dumps({"resposta": "0", "mensagem": "Certidão Emitida", "numero": "123",
                       "tipo": TIPO, "arquivo": "https://siat.maceio.al.gov.br/c.pdf"}))
INEXISTENTE = (200, json.dumps({"resposta": "1", "mensagem": "Cadastro inexistente"}))


@pytest.fixture(scope="module")
def navegador():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def abrir(navegador, monkeypatch):
    """Página cujas URLs são todas respondidas localmente; nada chega ao site real."""
    contextos = []

    def _abrir(*respostas, conexao="3", pagina=200):
        fila = list(respostas)
        ctx = navegador.new_context()
        contextos.append(ctx)
        page = ctx.new_page()

        def rota(route):
            url = route.request.url
            if url.endswith("certidao2.php"):
                html = (Path(__file__).parent / "pagina.html").read_text(encoding="utf-8")
                route.fulfill(status=pagina, body=html, content_type="text/html; charset=utf-8")
            elif "conexao.php" in url:
                route.fulfill(json={"resposta": conexao})
            elif url.endswith("dedipe.php"):
                status, corpo = fila.pop(0)
                route.fulfill(status=status, body=corpo)
            else:
                route.abort()

        page.route("**/*", rota)
        monkeypatch.setattr(site_maceio, "_baixar", lambda page, url: b"%PDF-" + url.encode())
        return page

    yield _abrir
    for ctx in contextos:
        ctx.close()


def test_sucesso(abrir):
    assert emitir(abrir(OK), CNPJ) == Resposta(
        TIPO, "123", b"%PDF-https://siat.maceio.al.gov.br/c.pdf", False)


def test_dois_seguidos_na_mesma_pagina(abrir):
    page = abrir(INEXISTENTE, OK, OK)
    assert emitir(page, CNPJ).inexistente is True
    assert emitir(page, CNPJ).inexistente is False


def test_recusa_do_site(abrir):
    with pytest.raises(Recusa, match="Múltiplos vínculos"):
        emitir(abrir((200, json.dumps({"resposta": "1", "mensagem": "Múltiplos vínculos"}))), CNPJ)


def test_inexistente_duas_vezes_vira_recusa(abrir):
    with pytest.raises(Recusa, match="inexistente"):
        emitir(abrir(INEXISTENTE, INEXISTENTE), CNPJ)


def test_numero_nao_reconhecido_pela_pagina(abrir):
    with pytest.raises(Recusa, match="não corresponde"):
        emitir(abrir(), "00000000000191")


@pytest.mark.parametrize("resposta", [(500, "erro"), (200, "<html>"), (200, "[]")])
def test_falha_de_comunicacao(abrir, resposta):
    with pytest.raises(FalhaComunicacao):
        emitir(abrir(resposta), CNPJ)


@pytest.mark.parametrize("status", [403, 429])
def test_bloqueio(abrir, status):
    with pytest.raises(SiteIndisponivel):
        emitir(abrir((status, "")), CNPJ)
    with pytest.raises(SiteIndisponivel):
        emitir(abrir(pagina=status), CNPJ)


def test_site_sobrecarregado(abrir):
    with pytest.raises(SiteIndisponivel):
        emitir(abrir(conexao="0"), CNPJ)


class PaginaFalsa:
    def __init__(self, status):
        self.request = self
        self.status = status

    def get(self, url, timeout):
        return self

    def body(self):
        return b"%PDF-"


def test_baixar():
    url = "https://siat.maceio.al.gov.br/c.pdf"
    assert site_maceio._baixar(PaginaFalsa(200), url) == b"%PDF-"
    with pytest.raises(FalhaComunicacao):
        site_maceio._baixar(PaginaFalsa(500), url)
    with pytest.raises(SiteIndisponivel):
        site_maceio._baixar(PaginaFalsa(403), url)
    with pytest.raises(FalhaComunicacao, match="endereço"):
        site_maceio._baixar(PaginaFalsa(200), "https://maceio.al.gov.br.exemplo.com/c.pdf")


def test_chrome_abre_minimizado():
    codigo = (
        "from playwright.sync_api import sync_playwright\n"
        "import site_maceio\n"
        "with sync_playwright() as p:\n"
        "    navegador, page = site_maceio.abrir_navegador(p)\n"
        "    cdp = page.context.new_cdp_session(page)\n"
        "    print(cdp.send('Browser.getWindowForTarget')['bounds']['windowState'])\n"
        "    navegador.close()\n")
    # Outro processo: o Playwright não aceita duas sessões síncronas no mesmo.
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True,
                       cwd=Path(__file__).parent.parent, timeout=60)
    assert r.stdout.strip() == "minimized", r.stderr
