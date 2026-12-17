"""Assina o manifesto de atualização (usado pela GitHub Action / release).

Uso:
    python tools/assinar-atualizacao.py --exe dist/NexusMIR4-1.1.0.exe \
        --versao 1.1.0 --base https://usuario.github.io/repo --notas "correções"

Saída: <site>/atualizacao.json assinado com NEXUS_UPDATE_PRIVATE_KEY.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def carregar_privada() -> Ed25519PrivateKey:
    valor = os.environ.get("NEXUS_UPDATE_PRIVATE_KEY") or ""
    if not valor.strip():
        raise SystemExit("NEXUS_UPDATE_PRIVATE_KEY vazio (secret não configurado?)")
    dados = valor.replace("\\n", "\n").encode() if "BEGIN" in valor else Path(valor).read_bytes()
    return serialization.load_pem_private_key(dados, password=None)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Assina o manifesto de atualização")
    parser.add_argument("--exe", required=True, help="instalador a publicar")
    parser.add_argument("--versao", required=True)
    parser.add_argument("--base", required=True, help="URL do GitHub Pages")
    parser.add_argument("--notas", default="")
    parser.add_argument("--versao-minima", default="",
                        help="versão mínima exigida (trava as anteriores)")
    parser.add_argument("--arquivo", default="", help="nome publicado do instalador")
    parser.add_argument("--url-exe", default="",
                        help="URL direta do instalador (ex.: asset da release)")
    parser.add_argument("--out", default="site", help="pasta de saída")
    args = parser.parse_args(argv)

    exe = Path(args.exe)
    if not exe.is_file():
        raise SystemExit(f"instalador não encontrado: {exe}")
    sha = hashlib.sha256(exe.read_bytes()).hexdigest()
    nome = args.arquivo or exe.name
    url = args.url_exe or (args.base.rstrip("/") + "/downloads/" + nome)
    payload = {
        "v": 1,
        "versao": args.versao,
        "url": url,
        "sha256": sha,
        "tamanho": exe.stat().st_size,
        "notas": args.notas,
        "publicado": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    if args.versao_minima:
        payload["versao_minima"] = args.versao_minima
    canonic = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assinatura = carregar_privada().sign(canonic)

    saida = Path(args.out)
    (saida / "downloads").mkdir(parents=True, exist_ok=True)
    if not args.url_exe:  # sem URL externa: o instalador vai para o Pages
        destino_exe = saida / "downloads" / nome
        if exe.resolve() != destino_exe.resolve():
            destino_exe.write_bytes(exe.read_bytes())
    (saida / "atualizacao.json").write_text(
        json.dumps({"payload": payload, "signature": b64(assinatura)},
                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"manifesto: {args.versao} · {sha[:16]}… · {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
