"""Tela de emissão, com o visual do Ajustador SPED."""
import ctypes
import math
import os
import queue
import random
import threading
import time
import webbrowser
from collections import Counter
from ctypes import wintypes
from pathlib import Path
from tkinter import filedialog
from urllib.parse import quote

import customtkinter as ctk

import emitir
from entrada import ErroEntrada, ler_excel

ctk.set_appearance_mode("dark")

FUNDO = "#18202D"
SUPERFICIE = "#212B3B"
BORDA = "#2E3A4F"
TEXTO = "#E7EBF3"
SUAVE = "#8B96AB"
MARCA = "#F2B544"
MARCA_HOVER = "#FFC65C"
TINTA = "#1A1406"
ERRO = "#F27C6B"

FONTE_TITULO = ("Bahnschrift SemiBold", 26)
FONTE_NUMERO = ("Bahnschrift SemiBold", 20)
FONTE_SPED = ("Consolas", 14)
FONTE_TEXTO = ("Segoe UI", 13)
FONTE_DESTAQUE = ("Segoe UI Semibold", 14)
FONTE_PEQUENA = ("Segoe UI", 11)
FONTE_BOTAO = ("Bahnschrift SemiBold", 16)

DEMAIS = "Demais"
GRUPOS = {
    "Negativa": "Negativa",
    "Positiva com efeito de negativa": "Positiva com efeito de negativa",
    "Negativa (sem cadastro)": "Negativa (sem cadastro)",
    "Positiva": "Positiva",
    DEMAIS: "Erro, outra ou não processado",
}
WHATSAPP = "https://wa.me/5582998017293?text=" + quote("Olá! Vim pelo programa Certidões de Maceió.")
LARGURA, ALTURA = 600, 615


def estimar(segundos, feitos, total):
    restante = segundos / feitos * (total - feitos)
    if not restante:
        return ""
    if restante < 60:
        return "faltam menos de 1 min"
    return f"faltam cerca de {math.ceil(restante / 60)} min"


def centro(area, largura, altura):
    esquerda, topo, direita, base = area
    return (esquerda + (direita - esquerda - largura) // 2,
            max(topo, topo + (base - topo - altura) // 2))


class _InfoMonitor(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def _area_do_monitor_do_mouse():
    """Área do monitor onde está o mouse, sem a barra de tarefas."""
    user32 = ctypes.WinDLL("user32")
    user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user32.MonitorFromPoint.restype = wintypes.HMONITOR
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_InfoMonitor)]
    ponto = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(ponto))
    info = _InfoMonitor(cbSize=ctypes.sizeof(_InfoMonitor))
    user32.GetMonitorInfoW(user32.MonitorFromPoint(ponto, 2), ctypes.byref(info))  # 2 = mais próximo
    r = info.rcWork
    return r.left, r.top, r.right, r.bottom


def _plural(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


class Tela(ctk.CTk):
    def __init__(self, executar=None, pasta_do_dia=emitir.pasta_do_dia):
        super().__init__(fg_color=FUNDO)
        self._executar = executar or emitir.executar
        self._pasta_do_dia = pasta_do_dia
        self._fila = queue.Queue()
        self._parar = threading.Event()
        self.empresas = []
        self.relatorio = None
        self.emitindo = False
        self.fechada = False
        self._fechar_ao_terminar = False

        self.title("Certidões de Maceió")
        self.resizable(False, False)
        self.geometry(f"{LARGURA}x{ALTURA}")
        self.protocol("WM_DELETE_WINDOW", self.fechar)
        self._montar()
        self._centralizar()

    def _centralizar(self):
        # Transparente até ir para o lugar. O tamanho real inclui a borda e a escala do Windows.
        self.attributes("-alpha", 0)
        self.update()
        r = wintypes.RECT()
        ctypes.WinDLL("user32").GetWindowRect(wintypes.HWND(int(self.wm_frame(), 16)), ctypes.byref(r))
        x, y = centro(_area_do_monitor_do_mouse(), r.right - r.left, r.bottom - r.top)
        self.wm_geometry(f"+{x}+{y}")
        self.update()
        self.attributes("-alpha", 1)

    # --- Construção ---

    def _montar(self):
        assinatura = ctk.CTkFrame(self, fg_color="transparent")
        assinatura.pack(side="bottom", pady=(0, 10))
        ctk.CTkLabel(assinatura, text="Desenvolvido por Romany Melo  ·  ", font=FONTE_PEQUENA,
                     text_color=SUAVE).pack(side="left")
        self.whatsapp = ctk.CTkLabel(assinatura, text="Falar no WhatsApp", font=FONTE_PEQUENA,
                                     text_color=SUAVE, cursor="hand2")
        self.whatsapp.pack(side="left")
        self.whatsapp.bind("<Enter>", lambda _: self.whatsapp.configure(text_color=MARCA))
        self.whatsapp.bind("<Leave>", lambda _: self.whatsapp.configure(text_color=SUAVE))
        self.whatsapp.bind("<Button-1>", lambda _: webbrowser.open(WHATSAPP))

        cabecalho = ctk.CTkFrame(self, fg_color="transparent")
        cabecalho.pack(fill="x", padx=32, pady=(26, 0))
        ctk.CTkLabel(cabecalho, text="Certidões de Maceió", font=FONTE_TITULO,
                     text_color=TEXTO).pack(side="left")
        ctk.CTkLabel(cabecalho, text="CNPJ", font=FONTE_SPED,
                     text_color=SUAVE).pack(side="left", padx=(12, 0), pady=(8, 0))
        ctk.CTkLabel(self, text="Emite a certidão de regularidade fiscal de cada empresa da planilha.",
                     font=FONTE_TEXTO, text_color=SUAVE).pack(anchor="w", padx=32, pady=(0, 18))

        cartao = self._cartao()
        cartao.grid_columnconfigure(0, weight=1)
        self.arquivo = ctk.CTkLabel(cartao, text="Nenhuma planilha escolhida", font=FONTE_DESTAQUE,
                                    text_color=SUAVE, anchor="w")
        self.arquivo.grid(row=0, column=0, sticky="w", padx=20, pady=(14, 0))
        self.detalhe = ctk.CTkLabel(cartao, text="Escolha o .xlsx com uma coluna CNPJ",
                                    font=FONTE_PEQUENA, text_color=SUAVE, anchor="w", height=18)
        self.detalhe.grid(row=1, column=0, sticky="w", padx=20, pady=(0, 14))
        self.botao_planilha = self._botao_secundario(cartao, "Escolher planilha", self.escolher)
        self.botao_planilha.grid(row=0, column=1, rowspan=2, padx=(10, 16))

        cartao = self._cartao(pady=(12, 0))
        cartao.grid_columnconfigure(0, weight=1)
        self.contagens = {}
        for i, (grupo, titulo) in enumerate(GRUPOS.items()):
            margem = (12 if i == 0 else 2, 12 if i == len(GRUPOS) - 1 else 2)
            ctk.CTkLabel(cartao, text=titulo, font=FONTE_TEXTO, text_color=TEXTO,
                         anchor="w").grid(row=i, column=0, sticky="w", padx=20, pady=margem)
            numero = ctk.CTkLabel(cartao, text="–", font=FONTE_NUMERO, text_color=BORDA, anchor="e")
            numero.grid(row=i, column=1, sticky="e", padx=20, pady=margem)
            self.contagens[grupo] = numero

        self.barra = ctk.CTkProgressBar(self, fg_color=BORDA, progress_color=MARCA, height=8)
        self.barra.set(0)
        self.barra.pack(fill="x", padx=32, pady=(18, 0))
        self.andamento = ctk.CTkLabel(self, text="", font=FONTE_PEQUENA, text_color=SUAVE, anchor="w")
        self.andamento.pack(fill="x", padx=34)

        self.botao = ctk.CTkButton(self, text="Emitir certidões", command=self.acionar,
                                   font=FONTE_BOTAO, text_color=TINTA, text_color_disabled=SUAVE,
                                   corner_radius=10, height=48)
        self.botao.pack(fill="x", padx=32, pady=(6, 0))
        self._pintar_botao(False)

        self.mensagem = ctk.CTkLabel(self, text="", font=FONTE_TEXTO, text_color=TEXTO, anchor="w",
                                     justify="left", wraplength=LARGURA - 68)
        self.mensagem.pack(fill="x", padx=34, pady=(8, 0))

        rodape = ctk.CTkFrame(self, fg_color="transparent")
        rodape.pack(side="bottom", fill="x", padx=32, pady=(0, 8))
        self.botao_pasta = self._botao_secundario(
            rodape, "Abrir pasta", lambda: os.startfile(self.relatorio.parent), "disabled")
        self.botao_pasta.pack(side="right")
        self.botao_relatorio = self._botao_secundario(
            rodape, "Abrir relatório", lambda: os.startfile(self.relatorio), "disabled")
        self.botao_relatorio.pack(side="right", padx=(0, 8))

    def _cartao(self, pady=0):
        cartao = ctk.CTkFrame(self, fg_color=SUPERFICIE, border_color=BORDA, border_width=1,
                              corner_radius=12)
        cartao.pack(fill="x", padx=32, pady=pady)
        return cartao

    def _botao_secundario(self, pai, texto, comando, estado="normal"):
        return ctk.CTkButton(pai, text=texto, command=comando, state=estado, font=FONTE_TEXTO,
                             text_color=TEXTO, text_color_disabled=SUAVE, fg_color="transparent",
                             hover_color=BORDA, border_color=BORDA, border_width=1,
                             corner_radius=8, width=140, height=36)

    # --- Estado da tela ---

    def _pintar_botao(self, ativo):
        self.botao.configure(state="normal" if ativo else "disabled",
                             fg_color=MARCA if ativo else BORDA, hover_color=MARCA_HOVER)

    def _avisar(self, texto, cor=TEXTO):
        self.mensagem.configure(text=texto, text_color=cor)

    def _mostrar_contagens(self, situacoes):
        totais = Counter(s if s in GRUPOS else DEMAIS for s in situacoes)
        for grupo, numero in self.contagens.items():
            alerta = grupo in ("Positiva", DEMAIS)
            cor = SUAVE if not totais[grupo] else ERRO if alerta else MARCA
            numero.configure(text=str(totais[grupo]), text_color=cor)

    # --- Planilha ---

    def escolher(self):
        caminho = filedialog.askopenfilename(title="Selecione a planilha de CNPJs",
                                             filetypes=[("Planilha do Excel", "*.xlsx")])
        if caminho:
            self.carregar(caminho)

    def carregar(self, caminho):
        self.empresas = []
        self._avisar("")
        self.andamento.configure(text="")
        self.barra.set(0)
        for numero in self.contagens.values():
            numero.configure(text="–", text_color=BORDA)
        self.arquivo.configure(text=Path(caminho).name, text_color=TEXTO)
        self.botao_planilha.configure(text="Trocar planilha")
        try:
            empresas = ler_excel(caminho)
            if not empresas:
                raise ErroEntrada("Nenhum CNPJ encontrado na planilha.")
            emitidas = len(emitir.ja_emitidas(empresas, self._pasta_do_dia()))
        except Exception as e:
            self.detalhe.configure(text="Não foi possível usar esta planilha")
            prefixo = "" if isinstance(e, ErroEntrada) else "Erro ao ler o relatório de hoje: "
            self._avisar(f"{prefixo}{e}", ERRO)
            self._pintar_botao(False)
            return
        invalidos = sum(bool(e.erro) for e in empresas)
        partes = [_plural(len(empresas), "CNPJ", "CNPJs")]
        if invalidos:
            partes.append(_plural(invalidos, "inválido", "inválidos"))
        if emitidas:
            partes.append(_plural(emitidas, "já emitida hoje", "já emitidas hoje"))
        self.detalhe.configure(text=" · ".join(partes))
        self.empresas = empresas
        self._pintar_botao(True)

    # --- Emissão ---

    def acionar(self):
        if self.emitindo:
            self._pedir_parada()
        else:
            self._iniciar()

    def _iniciar(self):
        self.emitindo = True
        self._parar.clear()
        self._motivo = ""
        self._progresso = ""
        self._inicio = time.monotonic()
        invalidos = ["Erro" for e in self.empresas if e.erro]
        try:
            emitidas = emitir.ja_emitidas(self.empresas, self._pasta_do_dia())
        except Exception:
            emitidas = []  # o mesmo erro volta pela emissão, com mensagem
        self._situacoes = [l.situacao for l in emitidas] + invalidos
        self._mostrar_contagens(self._situacoes)
        self.barra.set(0)
        self.andamento.configure(text="Abrindo o Chrome minimizado…")
        self._avisar("")
        self.botao.configure(text="Parar")
        for botao in (self.botao_planilha, self.botao_relatorio, self.botao_pasta):
            botao.configure(state="disabled")
        threading.Thread(target=self._trabalhar, daemon=True).start()
        self.after(100, self._ler_fila)

    def _trabalhar(self):
        # Outra thread: nada aqui pode mexer na tela, só colocar mensagens na fila.
        def por(tipo):
            return lambda *dados: self._fila.put((tipo, dados))
        try:
            fim = self._executar(
                self.empresas, pausar=lambda: self._parar.wait(random.uniform(*emitir.PAUSA)),
                ao_avancar=por("avanco"), avisar=por("aviso"), ao_parar=por("motivo"),
                deve_parar=self._parar.is_set)
            self._fila.put(("fim", fim))
        except Exception as e:
            self._fila.put(("falha", (str(e).splitlines() or [type(e).__name__])[:1]))

    def _ler_fila(self):
        while not self._fila.empty():
            tipo, dados = self._fila.get()
            if tipo == "avanco":
                self._avancar(*dados)
            elif tipo == "aviso":
                self._avisar(dados[0], ERRO)
            elif tipo == "motivo":
                self._motivo = dados[0]
            else:
                self._terminar(tipo, dados)
                return
        self.after(100, self._ler_fila)

    def _avancar(self, feitos, total, linha):
        self._situacoes.append(linha.situacao)
        self._mostrar_contagens(self._situacoes)
        self.barra.set(feitos / total)
        self._progresso = f"{feitos} de {total}"
        falta = estimar(time.monotonic() - self._inicio, feitos, total)
        self.andamento.configure(text=" · ".join(filter(None, [self._progresso, falta])))

    def _terminar(self, tipo, dados):
        self.emitindo = False
        if self._fechar_ao_terminar:
            self._destruir()
            return
        if tipo == "falha":
            self._avisar(f"Erro: {dados[0]}", ERRO)
            self.andamento.configure(text="")
        else:
            linhas, self.relatorio = dados
            self._mostrar_contagens(l.situacao for l in linhas)
            if self._motivo:
                self.andamento.configure(text=self._progresso)
                self._avisar(self._motivo, TEXTO if self._parar.is_set() else ERRO)
            else:
                self.barra.set(1)
                self.andamento.configure(text="")
                self._avisar("Concluído! Confira o relatório.")
        self.botao.configure(text="Emitir certidões")
        self._pintar_botao(True)
        self.botao_planilha.configure(state="normal")
        if self.relatorio:
            self.botao_relatorio.configure(state="normal")
            self.botao_pasta.configure(state="normal")

    def _pedir_parada(self):
        self._parar.set()
        self._pintar_botao(False)
        self._avisar("Parando… vou concluir o CNPJ atual e salvar o relatório.")

    def fechar(self):
        if self.emitindo:
            self._fechar_ao_terminar = True
            self._pedir_parada()
        else:
            self._destruir()

    def _destruir(self):
        self.fechada = True
        self.destroy()
