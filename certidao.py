"""Classificação e conferência do PDF da certidão."""
import io
import re

import pdfplumber

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


class PdfInvalido(Exception):
    pass


def classificar(tipo):
    tipo = tipo.upper()
    if "CADASTRO INEXISTENTE" in tipo:
        return "Negativa (sem cadastro)"
    if "POSITIVA" in tipo and "NEGATIVA" in tipo:
        return "Positiva com efeito de negativa"
    if "POSITIVA" in tipo:
        return "Positiva"
    if "NEGATIVA" in tipo:
        return "Negativa"
    return "Outra"


def extrair_dados(texto):
    # O "." no lugar dos acentos tolera PDFs que trocam a codificação.
    emissao = re.search(r"\),\s*(\d{1,2}) de (\w{3})\S* de (\d{4})", texto)
    validade = re.search(r"V.lida at.:\s*(\d{2}/\d{2}/\d{4})", texto)
    codigo = re.search(r"C.digo de autenticidade:\s*(\w+)", texto)
    data = ""
    if emissao and emissao[2].lower() in MESES:
        data = f"{int(emissao[1]):02d}/{MESES.index(emissao[2].lower()) + 1:02d}/{emissao[3]}"
    return {"emissao": data, "validade": validade[1] if validade else "",
            "codigo": codigo[1] if codigo else ""}


def extrair_nome(texto):
    bloco = re.search(r"Contribuinte CPF/CNPJ\s*\n(.*?)\nEndere", texto, re.S)
    if not bloco:
        return ""
    return " ".join(re.sub(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", "", bloco[1]).split())


def conferir_pdf(conteudo, cnpj):
    """Devolve o texto do PDF, ou PdfInvalido se não for a certidão do CNPJ pedido."""
    if not conteudo.startswith(b"%PDF-"):
        raise PdfInvalido("O site não devolveu um PDF")
    try:
        with pdfplumber.open(io.BytesIO(conteudo)) as pdf:
            texto = "\n".join(p.extract_text() or "" for p in pdf.pages)
    except Exception:
        raise PdfInvalido("PDF ilegível")
    encontrados = re.findall(r"\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}", texto)
    if cnpj not in (re.sub(r"\D", "", e) for e in encontrados):
        raise PdfInvalido("O PDF não contém o CNPJ consultado")
    return texto
