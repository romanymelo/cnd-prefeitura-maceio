import pytest
from openpyxl import Workbook

from entrada import Empresa, ErroEntrada, ler_env, ler_excel, normalizar_cnpj


@pytest.mark.parametrize("valor,esperado", [
    ("11.222.333/0001-81", ("11222333000181", "")),
    (11222333000181, ("11222333000181", "")),
    (11222333000181.0, ("11222333000181", "")),
    (191, ("00000000000191", "")),
    ("11222333000182", ("11222333000182", "CNPJ inválido")),
    ("00000000000000", ("00000000000000", "CNPJ inválido")),
    ("12ABC34501DE35", ("12ABC34501DE35", "CNPJ alfanumérico: não aceito pelo site")),
])
def test_normalizar(valor, esperado):
    assert normalizar_cnpj(valor) == esperado


def planilha(caminho, linhas):
    wb = Workbook()
    for linha in linhas:
        wb.active.append(linha)
    wb.save(caminho)
    return caminho


def test_ler_excel(tmp_path):
    arq = planilha(tmp_path / "c.xlsx", [
        [" cnpj ", "NOME"],
        ["11.222.333/0001-81", "Empresa A"],
        [None, None],
        [191, "Empresa B"],
        [11222333000181, "Repetida"],
    ])
    assert ler_excel(arq) == [
        Empresa("11222333000181", "Empresa A"), Empresa("00000000000191", "Empresa B")]


def test_sem_coluna_nome(tmp_path):
    arq = planilha(tmp_path / "c.xlsx", [["CNPJ"], [191]])
    assert ler_excel(arq) == [Empresa("00000000000191", "")]


def test_sem_coluna_cnpj(tmp_path):
    with pytest.raises(ErroEntrada, match="CNPJ"):
        ler_excel(planilha(tmp_path / "c.xlsx", [["Documento"], [191]]))


def test_arquivo_inexistente(tmp_path):
    with pytest.raises(ErroEntrada):
        ler_excel(tmp_path / "nada.xlsx")
    with pytest.raises(ErroEntrada):
        ler_env(tmp_path / ".env")


def test_arquivo_que_nao_e_excel(tmp_path):
    arq = tmp_path / "c.xlsx"
    arq.write_text("x")
    with pytest.raises(ErroEntrada):
        ler_excel(arq)


def test_ler_env(tmp_path):
    arq = tmp_path / ".env"
    arq.write_text("CNPJ1: 11222333000181\n\nOUTRA: 191\n", encoding="utf-8")
    assert ler_env(arq) == [Empresa("11222333000181")]
