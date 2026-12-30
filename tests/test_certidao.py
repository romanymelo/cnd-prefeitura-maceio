from types import SimpleNamespace

import pytest

import certidao
from certidao import PdfInvalido, classificar, conferir_pdf, extrair_dados


@pytest.mark.parametrize("tipo,esperado", [
    ("CERTIDAO POSITIVA CONTRIBUINTE GERAL", "Positiva"),
    ("CERTIDAO NEGATIVA CONTRIBUINTE GERAL", "Negativa"),
    ("Certidão Positiva com Efeito de Negativa", "Positiva com efeito de negativa"),
    ("CERTIDAO POSITIVA EFEITO NEGATIVA CONTRIBUINTE GERAL", "Positiva com efeito de negativa"),
    ("CERTIDÃO CADASTRO INEXISTENTE", "Negativa (sem cadastro)"),
    ("CERTIDAO DE BAIXA", "Outra"),
    ("", "Outra"),
])
def test_classificar(tipo, esperado):
    assert classificar(tipo) == esperado


def test_extrair_dados():
    texto = ("MACEIÓ (MCZ), 28 de Dezembro de 2026\nVálida até: 28/03/2027\n"
             "Código de autenticidade: ABC123")
    assert extrair_dados(texto) == {
        "emissao": "28/12/2026", "validade": "28/03/2027", "codigo": "ABC123"}


def test_extrair_dados_ausentes():
    assert extrair_dados("nada") == {"emissao": "", "validade": "", "codigo": ""}


class PdfFalso:
    pages = [SimpleNamespace(extract_text=lambda: "EMPRESA 11.222.333/0001-81")]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def test_conferir_pdf(monkeypatch):
    monkeypatch.setattr(certidao.pdfplumber, "open", lambda _: PdfFalso())
    assert "EMPRESA" in conferir_pdf(b"%PDF-1.4", "11222333000181")
    with pytest.raises(PdfInvalido):
        conferir_pdf(b"%PDF-1.4", "00000000000191")


@pytest.mark.parametrize("conteudo", [b"<html>", b"%PDF-corrompido"])
def test_conferir_pdf_ilegivel(conteudo):
    with pytest.raises(PdfInvalido):
        conferir_pdf(conteudo, "11222333000181")


@pytest.mark.parametrize("texto,esperado", [
    ("Contribuinte CPF/CNPJ\nLOJA A LTDA 11.222.333/0001-81\nEndereço\nRUA X", "LOJA A LTDA"),
    ("Contribuinte CPF/CNPJ\nLOJA DE NOME\nLONGO LTDA 11.222.333/0001-81\nEndereço", "LOJA DE NOME LONGO LTDA"),
    ("outro texto", ""),
])
def test_extrair_nome(texto, esperado):
    assert certidao.extrair_nome(texto) == esperado
