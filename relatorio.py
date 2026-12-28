"""Relatório em Excel."""
from dataclasses import astuple, dataclass
from datetime import datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

COLUNAS = {"Nome": 45, "CNPJ": 18, "Situação": 30, "Número": 14, "Emissão": 12, "Validade": 12,
           "Código de autenticidade": 24, "Arquivo": 48, "Observação": 60}
VERMELHO, VERDE, AMARELO = "FFC7CE", "C6EFCE", "FFEB9C"
CORES = {"Positiva": VERMELHO, "Negativa": VERDE, "Positiva com efeito de negativa": VERDE}


@dataclass
class Linha:
    nome: str = ""
    cnpj: str = ""
    situacao: str = ""
    numero: str = ""
    emissao: str = ""
    validade: str = ""
    codigo: str = ""
    arquivo: str = ""
    observacao: str = ""


def _gravar(caminho, linhas):
    wb = Workbook()
    ws = wb.active
    ws.title = "Certidões"
    ws.append(list(COLUNAS))
    for coluna, largura in zip("ABCDEFGHI", COLUNAS.values()):
        ws.column_dimensions[coluna].width = largura
        ws[f"{coluna}1"].font = Font(bold=True)
    for linha in linhas:
        ws.append(astuple(linha))
        ws.cell(ws.max_row, 3).fill = PatternFill("solid", fgColor=CORES.get(linha.situacao, AMARELO))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(caminho)


def salvar(caminho, linhas):
    try:
        _gravar(caminho, linhas)
        return True
    except PermissionError:
        return False


def salvar_final(caminho, linhas):
    if salvar(caminho, linhas):
        return caminho
    outro = caminho.with_name(f"{caminho.stem}_{datetime.now():%H%M%S}.xlsx")
    _gravar(outro, linhas)
    return outro


def carregar(caminho):
    if not caminho.exists():
        return []
    ws = load_workbook(caminho).active
    return [Linha(*(str(v or "") for v in linha))
            for linha in ws.iter_rows(min_row=2, max_col=len(COLUNAS), values_only=True)]
