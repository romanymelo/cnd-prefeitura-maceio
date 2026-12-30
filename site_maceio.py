"""Emissão da certidão pela página da Prefeitura de Maceió."""
import json
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

from playwright.sync_api import Error as ErroNavegador

URL = "https://www.online.maceio.al.gov.br/n/guias/certidao2.php"
LIMITE = 60  # segundos por espera


@dataclass
class Resposta:
    tipo: str
    numero: str
    pdf: bytes
    inexistente: bool


class FalhaComunicacao(Exception):
    """Falha passageira: vale tentar de novo."""


class Recusa(Exception):
    """O site respondeu que não emite para este CNPJ."""


class SiteIndisponivel(Exception):
    """Bloqueio ou serviço fora do ar: o robô deve parar."""


def abrir_navegador(playwright):
    """Abre o Chrome minimizado. O site recusa o modo invisível (headless)."""
    navegador = playwright.chromium.launch(channel="chrome", headless=False)
    page = navegador.new_page()
    cdp = page.context.new_cdp_session(page)
    janela = cdp.send("Browser.getWindowForTarget")["windowId"]
    cdp.send("Browser.setWindowBounds", {"windowId": janela, "bounds": {"windowState": "minimized"}})
    cdp.detach()
    return navegador, page


def _conferir_status(status):
    if status in (403, 429):
        raise SiteIndisponivel(f"O site bloqueou o acesso (HTTP {status})")
    if status != 200:
        raise FalhaComunicacao(f"O site respondeu HTTP {status}")


def _baixar(page, url):
    if not (urlsplit(url).hostname or "").endswith(".maceio.al.gov.br"):
        raise FalhaComunicacao("O endereço do PDF não é da prefeitura")
    r = page.request.get(url, timeout=LIMITE * 1000)
    _conferir_status(r.status)
    return r.body()


def _ler(resposta):
    _conferir_status(resposta.status)
    try:
        dados = json.loads(resposta.text())
    except ValueError:
        dados = None
    if not isinstance(dados, dict):
        raise FalhaComunicacao("Resposta inválida do site")
    return dados


def _emitir(page, cnpj, respostas, avisos):
    with page.expect_response(lambda r: "conexao.php" in r.url, timeout=LIMITE * 1000):
        _conferir_status(page.goto(URL, timeout=LIMITE * 1000).status)
    page.wait_for_function("document.getElementById('alert').textContent !== ''",
                           timeout=LIMITE * 1000)
    if page.is_disabled("#btn-submit"):
        raise SiteIndisponivel("Serviço indisponível no momento. O site sugere tentar após as 16h")
    avisos.clear()
    page.fill("#inscr", cnpj)
    page.click("#btn-submit")

    fim = time.monotonic() + LIMITE
    while time.monotonic() < fim:
        page.wait_for_timeout(200)
        if not respostas and avisos:
            raise Recusa(avisos[0])
        while respostas:
            resposta = respostas.pop(0)
            dados = _ler(resposta)
            inexistente = "inexistente" in json.loads(resposta.request.post_data)
            mensagem = str(dados.get("mensagem") or "")
            if str(dados.get("resposta")) == "0":
                return Resposta(str(dados.get("tipo") or ""), str(dados.get("numero") or ""),
                                _baixar(page, str(dados.get("arquivo") or "")), inexistente)
            if "inexistente" not in mensagem or inexistente:
                raise Recusa(mensagem or "O site recusou sem informar o motivo")
            avisos.clear()  # a própria página reenvia o pedido como "inexistente"
    raise FalhaComunicacao("O site não respondeu a tempo")


def emitir(page, cnpj):
    respostas, avisos = [], []

    def ao_responder(r):
        if r.url.endswith("dedipe.php") and r.request.method == "POST":
            respostas.append(r)

    def ao_avisar(dialogo):
        avisos.append(dialogo.message)
        dialogo.accept()

    page.on("response", ao_responder)
    page.on("dialog", ao_avisar)
    try:
        return _emitir(page, cnpj, respostas, avisos)
    except ErroNavegador as e:
        raise FalhaComunicacao(f"Falha de comunicação: {e.message.splitlines()[0]}")
    finally:
        page.remove_listener("response", ao_responder)
        page.remove_listener("dialog", ao_avisar)
