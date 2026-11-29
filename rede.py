"""Camada de rede TCP simples para partidas PvP."""

import json
import queue
import socket
import threading

from constantes import PORTA, Acao

ALF = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TAM_CODIGO = 7


def ip_local():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as so:
            so.connect(("8.8.8.8", 80))
            return so.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def codificar(ip):
    n = int.from_bytes(socket.inet_aton(ip), "big")
    t = ""
    for _ in range(TAM_CODIGO):
        t = ALF[n % 32] + t
        n //= 32
    return t[:4] + "-" + t[4:]


def decodificar(t):
    t = t.strip()
    if "." in t or ":" in t:
        h, _, p = t.lower().partition(":")
        porta = int(p) if p else PORTA
        if not h or not 0 < porta <= 65535:
            raise ValueError("endereço inválido")
        return h, porta
    codigo = t.upper().replace("-", "").replace(" ", "")
    if len(codigo) != TAM_CODIGO:
        raise ValueError("código incompleto")
    n = 0
    for ch in codigo:
        n = n * 32 + ALF.index(ch)
    if n >= 2**32:
        raise ValueError
    return socket.inet_ntoa(n.to_bytes(4, "big")), PORTA


class Rede:
    """Conexão TCP simples, mensagens JSON (uma por linha). Leitura em thread -> fila q."""

    def __init__(self):
        self.sock = self.srv = self.erro = None
        self.estado = "novo"
        self.q = queue.Queue()
        self.fechado = False

    def hospedar(self, porta):
        try:
            self.srv = socket.socket()
            self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.srv.bind(("", porta))
            self.srv.listen(1)
        except OSError as e:
            self.estado, self.erro = "erro", f"Não foi possível abrir a porta {porta}: {e.strerror or e}"
            return
        self.estado = "ouvindo"
        threading.Thread(target=self._aceitar, daemon=True).start()

    def _aceitar(self):
        try:
            c, _ = self.srv.accept()
            self.srv.close()
        except OSError:
            return
        self._ativar(c)

    def entrar(self, host, porta):
        self.estado = "conectando"

        def go():
            try:
                c = socket.create_connection((host, porta), timeout=8)
                c.settimeout(None)
            except (OSError, ValueError) as e:
                self.estado, self.erro = (
                    "erro",
                    f"Não consegui conectar em {host}:{porta} ({getattr(e, 'strerror', None) or e})",
                )
                return
            self._ativar(c)

        threading.Thread(target=go, daemon=True).start()

    def _ativar(self, c):
        if self.fechado:
            c.close()
            return
        c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock = c
        self.estado = "ok"
        threading.Thread(target=self._ler, daemon=True).start()

    def _ler(self):
        buf = b""
        try:
            while True:
                d = self.sock.recv(4096)
                if not d:
                    break
                buf += d
                while b"\n" in buf:
                    linha, buf = buf.split(b"\n", 1)
                    try:
                        m = json.loads(linha)
                    except ValueError:
                        continue
                    if isinstance(m, dict):
                        self.q.put(m)
        except OSError:
            pass
        if not self.fechado:
            self.q.put({"k": Acao.DESCONECTOU})

    def enviar(self, obj):
        try:
            self.sock.sendall((json.dumps(obj) + "\n").encode())
        except (OSError, AttributeError):
            self.q.put({"k": Acao.DESCONECTOU})

    def fechar(self):
        self.fechado = True
        for x in (self.sock, self.srv):
            try:
                x.shutdown(socket.SHUT_RDWR)
            except (OSError, AttributeError):
                pass
            try:
                x.close()
            except (OSError, AttributeError):
                pass
