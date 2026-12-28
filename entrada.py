"""Leitura e validação da lista de CNPJs."""
import re
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook


@dataclass
class Empresa:
    cnpj: str
    nome: str = ""
    erro: str = ""


class ErroEntrada(Exception):
    pass


def _digitos_conferem(cnpj):
    for tamanho in (12, 13):
        pesos = [(tamanho - 1 - i) % 8 + 2 for i in range(tamanho)]
        resto = sum(int(d) * p for d, p in zip(cnpj, pesos)) % 11
        if int(cnpj[tamanho]) != (0 if resto < 2 else 11 - resto):
            return False
    return True


def normalizar_cnpj(valor):
    """Devolve (cnpj, erro); erro vazio significa CNPJ válido."""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    cnpj = re.sub(r"[^0-9A-Z]", "", str(valor).upper())
    if re.fullmatch(r"[0-9A-Z]{12}\d{2}", cnpj) and not cnpj.isdigit():
        return cnpj, "CNPJ alfanumérico: não aceito pelo site"
    if cnpj.isdigit():
        cnpj = cnpj.zfill(14)
    if not re.fullmatch(r"\d{14}", cnpj) or len(set(cnpj)) == 1 or not _digitos_conferem(cnpj):
        return cnpj, "CNPJ inválido"
    return cnpj, ""


def _montar(pares):
    empresas = {}
    for valor, nome in pares:
        cnpj, erro = normalizar_cnpj(valor)
        empresas.setdefault(cnpj, Empresa(cnpj, nome, erro))
    return list(empresas.values())


def ler_excel(caminho):
    try:
        wb = load_workbook(caminho, read_only=True, data_only=True)
    except FileNotFoundError:
        raise ErroEntrada(f"Arquivo não encontrado: {caminho}")
    except PermissionError:
        raise ErroEntrada(f"Sem acesso ao arquivo (está aberto no Excel?): {caminho}")
    except Exception:
        raise ErroEntrada(f"O arquivo não é uma planilha .xlsx válida: {caminho}")
    try:
        linhas = list(wb.worksheets[0].iter_rows(values_only=True))
    finally:
        wb.close()
    cabecalho = [str(c or "").strip().upper() for c in linhas[0]] if linhas else []
    if "CNPJ" not in cabecalho:
        raise ErroEntrada("A primeira linha da planilha precisa ter uma coluna CNPJ.")
    i_cnpj = cabecalho.index("CNPJ")
    i_nome = cabecalho.index("NOME") if "NOME" in cabecalho else None
    return _montar(
        (linha[i_cnpj], str(linha[i_nome] or "").strip() if i_nome is not None else "")
        for linha in linhas[1:] if str(linha[i_cnpj] or "").strip())


def ler_env(caminho):
    try:
        texto = Path(caminho).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise ErroEntrada(f"Arquivo não encontrado: {caminho}")
    return _montar((v, "") for v in re.findall(r"^CNPJ\w*\s*[:=]\s*(\S+)", texto, re.M))
