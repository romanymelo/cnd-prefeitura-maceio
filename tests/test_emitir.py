from pathlib import Path

import pytest

import emitir as cmd
from certidao import PdfInvalido
from entrada import Empresa
from relatorio import carregar
from site_maceio import FalhaComunicacao, Recusa, Resposta, SiteIndisponivel

A, B, C = "11222333000181", "00000000000191", "11444777000161"
TEXTO = "MACEIÓ (MCZ), 28 de Dezembro de 2026\nVálida até: 28/03/2027\nCódigo de autenticidade: ABC"
POSITIVA = Resposta("CERTIDAO POSITIVA CONTRIBUINTE GERAL", "123", b"%PDF-x", False)


@pytest.fixture(autouse=True)
def pdf_ok(monkeypatch):
    monkeypatch.setattr(cmd, "conferir_pdf", lambda conteudo, cnpj: TEXTO)


class Emissor:
    """Devolve (ou lança) os resultados na ordem; o último se repete."""
    def __init__(self, *resultados):
        self.resultados, self.chamadas = list(resultados), []

    def __call__(self, cnpj):
        self.chamadas.append(cnpj)
        r = self.resultados.pop(0) if len(self.resultados) > 1 else self.resultados[0]
        if isinstance(r, (Exception, KeyboardInterrupt)):
            raise r
        return r


def rodar(pasta, emissor, *cnpjs):
    return cmd.processar([Empresa(c, "Nome") for c in cnpjs], pasta, emissor, lambda: None)


def situacoes(linhas):
    return [l.situacao for l in linhas]


def test_sucesso(tmp_path):
    [l] = rodar(tmp_path, Emissor(POSITIVA), A)
    assert (tmp_path / f"Nome_{A}_POSITIVA.pdf").read_bytes() == b"%PDF-x"
    assert (l.nome, l.cnpj, l.situacao, l.numero, l.emissao, l.validade, l.codigo, l.arquivo) == (
        "Nome", A, "Positiva", "123", "28/12/2026", "28/03/2027", "ABC", f"Nome_{A}_POSITIVA.pdf")
    assert carregar(tmp_path / "relatorio.xlsx") == [l]


def test_inexistente(tmp_path):
    [l] = rodar(tmp_path, Emissor(Resposta("CERTIDÃO CADASTRO INEXISTENTE", "1", b"%PDF-", True)), A)
    assert (l.situacao, l.observacao, l.arquivo) == (
        "Negativa (sem cadastro)", "Sem cadastro no município", f"Nome_{A}_NEGATIVA_SEM_CADASTRO.pdf")


def test_tipo_desconhecido(tmp_path):
    [l] = rodar(tmp_path, Emissor(Resposta("CERTIDAO DE BAIXA", "1", b"%PDF-", False)), A)
    assert l.situacao == "Outra" and "CERTIDAO DE BAIXA" in l.observacao


def test_cnpj_invalido_nao_consulta(tmp_path):
    emissor = Emissor(POSITIVA)
    [l] = cmd.processar([Empresa("123", "X", "CNPJ inválido")], tmp_path, emissor, lambda: None)
    assert (l.situacao, l.observacao, emissor.chamadas) == ("Erro", "CNPJ inválido", [])


def test_tenta_de_novo_na_falha_de_comunicacao(tmp_path):
    emissor = Emissor(FalhaComunicacao("x"), FalhaComunicacao("x"), POSITIVA)
    assert situacoes(rodar(tmp_path, emissor, A)) == ["Positiva"]
    assert len(emissor.chamadas) == 3


def test_recusa_nao_repete(tmp_path):
    emissor = Emissor(Recusa("Múltiplos vínculos"))
    [l] = rodar(tmp_path, emissor, A)
    assert (l.situacao, l.observacao, len(emissor.chamadas)) == ("Erro", "Múltiplos vínculos", 1)


def test_pdf_invalido_nao_e_gravado(tmp_path, monkeypatch):
    def falha(conteudo, cnpj):
        raise PdfInvalido("O PDF não contém o CNPJ consultado")
    monkeypatch.setattr(cmd, "conferir_pdf", falha)
    [l] = rodar(tmp_path, Emissor(POSITIVA), A)
    assert l.situacao == "Erro" and not list(tmp_path.glob("*.pdf"))


def test_para_apos_cinco_falhas_seguidas(tmp_path):
    emissor = Emissor(FalhaComunicacao("sem resposta"))
    linhas = rodar(tmp_path, emissor, *(str(n) * 14 for n in range(1, 8)))
    assert len(emissor.chamadas) == 15
    assert situacoes(linhas) == ["Erro"] * 5 + ["Não processado"] * 2


@pytest.mark.parametrize("parada", [SiteIndisponivel("bloqueio"), KeyboardInterrupt()])
def test_interrupcao(tmp_path, parada):
    linhas = rodar(tmp_path, Emissor(POSITIVA, parada), A, B, C)
    assert situacoes(linhas) == ["Positiva", "Não processado", "Não processado"]
    assert carregar(tmp_path / "relatorio.xlsx") == linhas


def test_retomada_no_mesmo_dia(tmp_path):
    rodar(tmp_path, Emissor(POSITIVA, Recusa("x")), A, B)
    emissor = Emissor(POSITIVA)
    assert situacoes(rodar(tmp_path, emissor, A, B)) == ["Positiva", "Positiva"]
    assert emissor.chamadas == [B]


def test_retomada_com_pdf_apagado(tmp_path):
    rodar(tmp_path, Emissor(POSITIVA), A)
    (tmp_path / f"Nome_{A}_POSITIVA.pdf").unlink()
    emissor = Emissor(POSITIVA)
    rodar(tmp_path, emissor, A)
    assert emissor.chamadas == [A]


def test_retomada_usa_o_relatorio_mais_recente(tmp_path):
    rodar(tmp_path, Emissor(POSITIVA), A)
    (tmp_path / "relatorio.xlsx").rename(tmp_path / "relatorio_101010.xlsx")
    emissor = Emissor(POSITIVA)
    rodar(tmp_path, emissor, A)
    assert emissor.chamadas == []


def test_outra_lista_no_mesmo_dia(tmp_path):
    rodar(tmp_path, Emissor(POSITIVA), A)
    assert [l.cnpj for l in rodar(tmp_path, Emissor(POSITIVA), B)] == [A, B]


def test_pausa_entre_consultas(tmp_path):
    pausas = []
    cmd.processar([Empresa(A), Empresa(B)], tmp_path, Emissor(POSITIVA), lambda: pausas.append(1))
    assert len(pausas) == 1


def test_main_arquivo_inexistente(monkeypatch, capsys):
    monkeypatch.setattr(cmd, "sync_playwright", lambda: pytest.fail("abriu o navegador"))
    assert cmd.main(["naoexiste.xlsx"]) == 1
    assert "não encontrado" in capsys.readouterr().out


@pytest.mark.parametrize("nome,esperado", [
    ("Padaria São José S/A", "Padaria São José S A"),
    ('A: "B" <C>|D?*\\E\n F.', "A B C D E F"),
    ("X" * 100, "X" * 80),
])
def test_nome_do_arquivo(tmp_path, nome, esperado):
    [l] = cmd.processar([Empresa(A, nome)], tmp_path, Emissor(POSITIVA), lambda: None)
    assert l.arquivo == f"{esperado}_{A}_POSITIVA.pdf" and l.nome == nome
    assert (tmp_path / l.arquivo).is_file()


def test_sem_nome_usa_a_razao_social_do_pdf(tmp_path, monkeypatch):
    texto = "Contribuinte CPF/CNPJ\nLOJA FICTICIA LTDA 11.222.333/0001-81\nEndereço\nRUA X\n" + TEXTO
    monkeypatch.setattr(cmd, "conferir_pdf", lambda conteudo, cnpj: texto)
    [l] = cmd.processar([Empresa(A)], tmp_path, Emissor(POSITIVA), lambda: None)
    assert (l.nome, l.arquivo) == ("LOJA FICTICIA LTDA", f"LOJA FICTICIA LTDA_{A}_POSITIVA.pdf")


def test_sem_nome_em_lugar_nenhum(tmp_path):
    [l] = cmd.processar([Empresa(A)], tmp_path, Emissor(POSITIVA), lambda: None)
    assert l.arquivo == f"{A}_POSITIVA.pdf"


def test_avisa_cada_avanco(tmp_path):
    avancos = []
    cmd.processar([Empresa(A), Empresa(B)], tmp_path, Emissor(POSITIVA), lambda: None,
                  ao_avancar=lambda feitos, total, l: avancos.append((feitos, total, l.situacao)))
    assert avancos == [(1, 2, "Positiva"), (2, 2, "Positiva")]


def test_parar_conclui_o_atual_e_marca_o_restante(tmp_path):
    emissor, motivos = Emissor(POSITIVA), []
    linhas = cmd.processar([Empresa(c) for c in (A, B, C)], tmp_path, emissor, lambda: None,
                           ao_parar=motivos.append, deve_parar=lambda: len(emissor.chamadas) == 1)
    assert situacoes(linhas) == ["Positiva", "Não processado", "Não processado"]
    assert carregar(tmp_path / "relatorio.xlsx") == linhas
    assert motivos == ["Interrompido por você."]


def test_parar_nao_insiste_nas_tentativas(tmp_path):
    emissor = Emissor(FalhaComunicacao("x"))
    cmd.processar([Empresa(A)], tmp_path, emissor, lambda: None,
                  deve_parar=lambda: len(emissor.chamadas) == 1)
    assert len(emissor.chamadas) == 1


@pytest.mark.parametrize("erro,trecho", [
    (SiteIndisponivel("O site bloqueou o acesso"), "bloqueou"),
    (FalhaComunicacao("x"), "5 falhas"),
])
def test_informa_o_motivo_da_parada(tmp_path, erro, trecho):
    motivos = []
    cmd.processar([Empresa(str(n) * 14) for n in range(1, 8)], tmp_path, Emissor(erro),
                  lambda: None, ao_parar=motivos.append)
    assert len(motivos) == 1 and trecho in motivos[0]


def test_emitidas_da_lista(tmp_path):
    rodar(tmp_path, Emissor(POSITIVA, Recusa("x")), A, B)
    assert [l.cnpj for l in cmd.ja_emitidas([Empresa(A), Empresa(B), Empresa(C)], tmp_path)] == [A]
    assert cmd.ja_emitidas([Empresa(A)], tmp_path / "vazia") == []


def test_raiz_no_executavel(monkeypatch):
    assert cmd.raiz() == Path(cmd.__file__).parent
    monkeypatch.setattr(cmd.sys, "frozen", True, raising=False)
    monkeypatch.setattr(cmd.sys, "executable", r"C:\Programas\Certidoes.exe")
    assert cmd.raiz() == Path(r"C:\Programas")
