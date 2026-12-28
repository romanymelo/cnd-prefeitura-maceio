from openpyxl import Workbook, load_workbook

from relatorio import Linha, carregar, salvar, salvar_final

LINHAS = [Linha(nome="A", cnpj="00000000000191", situacao="Positiva", observacao="x"),
          Linha(nome="B", cnpj="11222333000181", situacao="Negativa")]


def test_ida_e_volta(tmp_path):
    arq = tmp_path / "r.xlsx"
    assert salvar(arq, LINHAS)
    assert carregar(arq) == LINHAS


def test_carregar_inexistente(tmp_path):
    assert carregar(tmp_path / "r.xlsx") == []


def test_cabecalho_e_destaque(tmp_path):
    arq = tmp_path / "r.xlsx"
    salvar(arq, LINHAS)
    ws = load_workbook(arq).active
    assert [c.value for c in ws[1]] == [
        "Nome", "CNPJ", "Situação", "Número", "Emissão", "Validade",
        "Código de autenticidade", "Arquivo", "Observação"]
    assert ws["C2"].fill.fgColor.rgb != ws["C3"].fill.fgColor.rgb


def test_relatorio_aberto_no_excel(tmp_path, monkeypatch):
    arq = tmp_path / "relatorio.xlsx"
    original = Workbook.save

    def save(self, destino):
        if str(destino) == str(arq):
            raise PermissionError
        original(self, destino)

    monkeypatch.setattr(Workbook, "save", save)
    assert salvar(arq, LINHAS) is False
    outro = salvar_final(arq, LINHAS)
    assert outro != arq and carregar(outro) == LINHAS
