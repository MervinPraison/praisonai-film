# praisonai-film

Private workspace for PraisonAI film/movie tooling.

## Reserved package names

Placeholder releases hold these namespaces:

| Name | PyPI | npm |
|------|------|-----|
| `aimovie` | https://pypi.org/project/aimovie/ | https://www.npmjs.com/package/aimovie |
| `aifilm` | https://pypi.org/project/aifilm/ | https://www.npmjs.com/package/aifilm |
| `aiagent` | https://pypi.org/project/aiagent/ | https://www.npmjs.com/package/aiagent |
| `aiagents` | https://pypi.org/project/aiagents/ | https://www.npmjs.com/package/aiagents |

Source layout:

```
packages/pypi/{aimovie,aifilm,aiagent,aiagents}/
packages/npm/{aimovie,aifilm,aiagent,aiagents}/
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
