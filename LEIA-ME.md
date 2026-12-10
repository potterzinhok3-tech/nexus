# Repositório de licenças e atualizações — Nexus MIR4

Repositório **separado e pequeno**: só ele vai para o GitHub. O código do app
fica privado na sua máquina.

```
licencas-repo/
  .github/workflows/licencas.yml      # assina licenças (CSV/planilha)
  .github/workflows/atualizacao.yml   # assina o manifesto de atualização
  tools/assinar-planilha.py
  tools/assinar-atualizacao.py
  tools/gerar-chave.py                # gera NX4K-… para enviar ao cliente
  licencas.csv
```

## Secrets

| Secret | Conteúdo |
| --- | --- |
| `NEXUS_PRIVATE_KEY_B64` | PEM da chave privada em base64, uma linha |
| `SHEET_CSV_URL` | (opcional) CSV publicado da planilha |

## Licenças

- **Por chave** (envie `NX4K-…` ao cliente): linha com `chave` preenchida e
  `hwid` vazio.
- **Por máquina**: linha com `hwid` (ID copiado na aba Licença).

## Atualizações

1. Suba `__version__` no app e gere `dist\NexusMIR4-<versao>.exe`.
2. Crie uma **release** com a tag `v<versao>` e anexe o instalador.
3. O workflow `atualizacao` publica `atualizacao.json` assinado.

O app checa ao abrir e instala por **Configurações → Atualizações**.

## Pages

Settings → Pages → *Deploy from a branch* → `gh-pages` / `root`.
