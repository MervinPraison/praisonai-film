# praisonai-film

Private workspace for PraisonAI film/movie tooling.

## Reserved package names

Placeholder releases hold these namespaces:

| Name | PyPI | npm |
|------|------|-----|
| `aimovie` | https://pypi.org/project/aimovie/ | pending |
| `aifilm` | https://pypi.org/project/aifilm/ | pending |

Source layout:

```
packages/pypi/aimovie/
packages/pypi/aifilm/
packages/npm/aimovie/
packages/npm/aifilm/
```

## Publish reserved names

PyPI packages were published as `0.0.1` placeholders.

For npm (requires `NPM_TOKEN` repo secret):

```bash
gh secret set NPM_TOKEN --repo MervinPraison/praisonai-film
gh workflow run "Publish Reserved Packages" --repo MervinPraison/praisonai-film -f target=npm
```

Publish everything (PyPI + npm):

```bash
gh workflow run "Publish Reserved Packages" --repo MervinPraison/praisonai-film -f target=all
```

Secrets: `PYPI_TOKEN`, `NPM_TOKEN` (sync `PYPI_TOKEN` from PraisonAI via **Sync Claude Secrets** or set manually).
