"""Gera chaves de ativação (NX4K-XXXX-XXXX-XXXX) para enviar ao cliente.

A chave em si não tem segredo: ela identifica a linha da planilha. Quem assina
a licença é o workflow (GitHub Action), e o app troca a chave pela licença
publicada.

Uso:
    python tools/gerar-chave.py            # 1 chave
    python tools/gerar-chave.py -n 5       # 5 chaves
"""

from __future__ import annotations

import argparse
import secrets
import sys

ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sem I/O/0/1


def gerar() -> str:
    corpo = "".join(secrets.choice(ALFABETO) for _ in range(12))
    return "NX4K-" + "-".join(corpo[i:i + 4] for i in range(0, 12, 4))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gera chaves de ativação Nexus MIR4")
    parser.add_argument("-n", "--quantidade", type=int, default=1)
    args = parser.parse_args(argv)
    for _ in range(max(1, min(500, args.quantidade))):
        print(gerar())
    return 0


if __name__ == "__main__":
    sys.exit(main())
