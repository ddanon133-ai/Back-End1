# Molecular Brain Research API — v0.1.0
Docker/FastAPI backend for Base44. Research prototype, not a clinical tool.

## What works, and what does not
| Feature | Implementation | Validation / dependency |
| --- | --- | --- |
| SMILES validation, formula, descriptors, 2D SVG | RDKit, independent of PubChem | Requires Docker dependencies; RDKit tests supplied |
| 3D structure | ETKDGv3, MMFF94 or UFF, MolBlock | Requires RDKit; one conformer, no experimental validation |
| Docking | Vina Python API + Meeko, queued, PDBQT poses | Requires researcher-curated receptor PDBQT, validated pocket, controls; no assets included |
| Registered brain atlas | NIfTI label processing, affine centroids and region meshes | Requires a licensed local atlas; preparation script downloads Harvard-Oxford cortical atlas |
| Receptor overlay | Reads curated, atlas-aligned CSV | No receptor distribution dataset bundled |
| Database lookup | PubChem, ChEMBL, UniProt, RCSB, AlphaFold, Allen | Requires network; returns records, not inferred effects; upstream APIs may change |
| Time model | SciPy normalized first-order absorption/elimination with brain effect compartment | All parameters user-supplied; not a dose, real drug PK or validated BBB prediction |
| Receptor selectivity / BBB / ADMET / efficacy | Explicitly unavailable | Requires calibrated independent models and experimental validation |

A connected hybrid SMILES can be analyzed without a compound ID. A dot-separated combination is not one chemically bonded molecule. Parent medication activity is never automatically assigned to a hybrid. Atlas anatomy and receptor expression are not evidence of drug localization or clinical efficacy; docking does not establish receptor agonism/antagonism.

## Quick start (Docker Desktop or Linux Docker)
1. Extract the ZIP and open a terminal in the folder containing Dockerfile.
2. Generate a secret: `python -c "import secrets;print(secrets.token_hex(32))"`.
3. Build and test:

```sh
docker build -t molecular-brain-api .
docker run --rm molecular-brain-api python -m unittest discover -s tests -v
docker run --rm -p 10000:10000 -e API_KEY=YOUR_GENERATED_SECRET molecular-brain-api
```

4. Visit http://localhost:10000/health and /docs. For requests to protected routes click Authorize if an auth widget is available, or enter the X-API-Key header in the operation's parameters. The docs UI is public; protected routes require the secret.
5. Smoke test in another terminal (replace the secret):

```sh
curl http://localhost:10000/health
curl -H "X-API-Key: YOUR_GENERATED_SECRET" http://localhost:10000/capabilities
curl -X POST http://localhost:10000/analyze -H "Content-Type: application/json" -H "X-API-Key: YOUR_GENERATED_SECRET" -d '{"smiles":"CCO"}'
```

See [Render deployment](docs/RENDER.md), [API contract](docs/API.md), [scientific data preparation](docs/DATA.md) and [Base44 integration](docs/BASE44.md).

## Operational limits
Use one worker and one instance initially: queued docking jobs are in RAM, not durable across deploys or restarts. Maximum 3 outstanding jobs, 20 retained jobs (finished records eligible for cleanup after 30 minutes); no cross-user data isolation. Do not share the API key with browsers or end users. Put authentication, per-user ownership, request size limits and rate limits in Base44's server layer or an API gateway before public use. Use a persistent external worker/queue/storage before multi-instance deployments. Jobs cannot be canceled by this prototype. Docker and full scientific dependency installation were not available in the authoring environment; the image must pass tests after build before deploying.
