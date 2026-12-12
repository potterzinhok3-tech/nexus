"""Assina as licenças a partir de uma planilha CSV (GitHub Action).

Entrada: CSV com as colunas
    cliente, plano, hwid, assentos, dias, expira, revogada, features

- ``expira`` (AAAA-MM-DD) tem prioridade sobre ``dias``;
- ``revogada`` = sim/1/true remove a licença da publicação;
- linha sem ``hwid`` é ignorada (licença presa a uma máquina);
- saída: ``site/licencas/<HWID>.lic`` + ``site/licencas/index.json``.

Chave privada: variável ``NEXUS_PRIVATE_KEY`` (caminho do PEM).

Uso:
    python tools/assinar-planilha.py --csv licencas.csv --out site
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PREFIX = "NX4"
SCHEMA = 2
REVOGADA = {"sim", "s", "1", "true", "yes", "y", "x"}
import re

CHAVE_RE = re.compile(r"^NX4K(?:-[A-Z0-9]{4}){3}$")


def normalizar_chave(valor: str) -> str:
    """``nx4k abcd efgh jklm`` -> ``NX4K-ABCD-EFGH-JKLM`` (ou '')."""
    bruto = re.sub(r"[^A-Za-z0-9]", "", str(valor or "")).upper()
    if not bruto.startswith("NX4K"):
        return ""
    corpo = bruto[4:]
    if len(corpo) != 12:
        return ""
    return "NX4K-" + "-".join(corpo[i:i + 4] for i in range(0, 12, 4))


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).strip().lower()


def ler_csv(origem: str) -> list[dict]:
    if origem.startswith(("http://", "https://")):
        with urllib.request.urlopen(origem, timeout=30) as resposta:
            bruto = resposta.read()
    else:
        bruto = Path(origem).read_bytes()
    for codificacao in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            texto = bruto.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SystemExit("não foi possível decodificar o CSV")
    leitor = csv.DictReader(io.StringIO(texto))
    linhas = []
    for bruta in leitor:
        linha = {normalizar(k): (v or "").strip() for k, v in bruta.items() if k}
        if any(linha.values()):
            linhas.append(linha)
    return linhas


def b64url(data: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def carregar_privada() -> Ed25519PrivateKey:
    """Aceita caminho de arquivo ou o próprio PEM (útil em GitHub Actions)."""
    valor = os.environ.get("NEXUS_PRIVATE_KEY") or ""
    if not valor.strip():
        raise SystemExit("NEXUS_PRIVATE_KEY vazio (secret não configurado?)")
    if "BEGIN" in valor:
        dados = valor.replace("\\n", "\n").encode("utf-8")
    else:
        caminho = Path(valor)
        if not caminho.is_file():
            raise SystemExit(f"NEXUS_PRIVATE_KEY não aponta para um PEM válido: {valor}")
        dados = caminho.read_bytes()
    try:
        return serialization.load_pem_private_key(dados, password=None)
    except (ValueError, TypeError) as exc:
        raise SystemExit(f"chave privada inválida no NEXUS_PRIVATE_KEY: {exc}") from exc


def assinar(privada: Ed25519PrivateKey, *, hwid: str, cliente: str, plano: str,
            expira: datetime | None, features: list[str], nota: str = "",
            chave: str = "") -> str:
    payload = {
        "v": SCHEMA,
        "id": (chave.replace("-", "")[-12:] if chave else hwid[-12:]),
        "plan": plano or "pro",
        "customer": cliente,
        "hwid": hwid.upper(),
        "key": chave,
        "issued": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "expires": expira.replace(microsecond=0).isoformat() if expira else "",
        "features": features or ["all"],
        "note": nota,
    }
    dados = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return f"{PREFIX}-{b64url(dados)}.{b64url(privada.sign(dados))}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Assina licenças de uma planilha CSV")
    parser.add_argument("--csv", required=True, help="arquivo ou URL do CSV")
    parser.add_argument("--out", default="site", help="pasta de saída (Pages)")
    args = parser.parse_args(argv)

    privada = carregar_privada()
    linhas = ler_csv(args.csv)
    destino = Path(args.out) / "licencas"
    destino.mkdir(parents=True, exist_ok=True)
    chaves_dir = destino / "chaves"
    chaves_dir.mkdir(parents=True, exist_ok=True)

    # limpa as licenças antigas para refletir revogações/remoções
    for antigo in destino.glob("*.lic"):
        antigo.unlink()
    for antigo in chaves_dir.glob("*.lic"):
        antigo.unlink()

    hoje = datetime.now(timezone.utc).replace(microsecond=0)
    indice = []
    ignoradas = []
    revogadas_chaves = []
    revogadas_hwids = []
    for linha in linhas:
        hwid = "".join(linha.get("hwid", "").split()).upper()
        chave = normalizar_chave(linha.get("chave", ""))
        rotulo = linha.get("cliente") or chave or hwid or "?"
        if linha.get("chave") and not chave:
            ignoradas.append((rotulo, "chave inválida"))
            continue
        if not hwid and not chave:
            ignoradas.append((rotulo, "sem HWID nem chave"))
            continue
        if normalizar(linha.get("revogada", "")) in REVOGADA:
            ignoradas.append((rotulo, "revogada"))
            if chave:
                revogadas_chaves.append(chave)
            if hwid:
                revogadas_hwids.append(hwid)
            continue
        # Licença por chave só é publicada presa a uma máquina. Sem HWID, a
        # chave antiga entra na lista de revogadas (o .lic portátil deixa de
        # ser aceito pelo aplicativo).
        if chave and not hwid:
            ignoradas.append((rotulo, "chave sem HWID — vincule a uma máquina"))
            revogadas_chaves.append(chave)
            continue
        expira = None
        if linha.get("expira"):
            try:
                expira = datetime.fromisoformat(linha["expira"]).replace(tzinfo=timezone.utc)
            except ValueError:
                ignoradas.append((rotulo, "data inválida"))
                continue
        else:
            try:
                dias = int(linha.get("dias") or 365)
            except ValueError:
                dias = 365
            if dias > 0:
                expira = hoje + timedelta(days=dias)
        if expira and expira < hoje:
            ignoradas.append((rotulo, "expirada"))
            continue
        recursos = [item.strip() for item in (linha.get("features") or "all").split(",")
                    if item.strip()] or ["all"]
        licenca = assinar(privada, hwid=hwid, cliente=linha.get("cliente", ""),
                          plano=linha.get("plano", ""), expira=expira,
                          features=recursos, nota=linha.get("nota", ""), chave=chave)
        if hwid:
            (destino / f"{hwid}.lic").write_text(licenca + "\n", encoding="utf-8")
        if chave:
            (chaves_dir / f"{chave}.lic").write_text(licenca + "\n", encoding="utf-8")
        indice.append({"hwid": hwid, "chave": chave,
                       "cliente": linha.get("cliente", ""),
                       "plano": linha.get("plano", ""),
                       "expira": expira.isoformat() if expira else ""})

    # Lista pública de revogadas (o app consulta e recusa estas chaves/HWIDs).
    (destino / "revogadas.json").write_text(
        json.dumps({"atualizado": hoje.isoformat(),
                    "chaves": sorted(set(revogadas_chaves)),
                    "hwids": sorted(set(revogadas_hwids))},
                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # O índice antigo expunha chaves/HWIDs; não é mais publicado.
    try:
        (destino / "index.json").unlink()
    except OSError:
        pass
    # página inicial simples (Pages exige index.html)
    (Path(args.out) / "index.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>Nexus MIR4 — licenças</title>"
        "<h1>Nexus MIR4</h1><p>Servidor de licenças ativo.</p>"
        f"<p>{len(indice)} licença(s) publicada(s).</p>\n", encoding="utf-8")

    print(f"publicadas: {len(indice)} · ignoradas: {len(ignoradas)}")
    for nome, motivo in ignoradas:
        print(f"  - {nome}: {motivo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
