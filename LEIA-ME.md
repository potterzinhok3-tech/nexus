# Repositório de licenças — Nexus MIR4

Este é um repositório **separado e pequeno**: só ele precisa ir para o GitHub.
O código do app fica privado na sua máquina.

```
licencas-repo/
  .github/workflows/licencas.yml   # assina e publica no Pages
  tools/assinar-planilha.py        # assinador (cópia de tools/ do app)
  licencas.csv                     # fonte (ou use a planilha do Google)
```

## Para que serve cada secret

| Secret | Conteúdo |
| --- | --- |
| `NEXUS_PRIVATE_KEY` | o **conteúdo** de `chaves-licenca/nexus-mir4-private.pem` |
| `SHEET_CSV_URL` | (opcional) CSV publicado da planilha |

## Passos

1. Crie o repositório (privado serve) e envie esta pasta.
2. Settings → Secrets and variables → Actions → crie os secrets acima.
3. Settings → Pages → *Deploy from a branch* → `gh-pages` / `root`.
4. Actions → **licencas** → *Run workflow*.
5. Abra `https://<usuario>.github.io/<repo>/licencas/index.json` para confirmar.
6. Nas próximas vezes: edite o `licencas.csv` (ou a planilha) e rode o workflow.

O app **não** precisa do repositório completo para ativar: ele baixa só
`licencas/<HWID>.lic`.
