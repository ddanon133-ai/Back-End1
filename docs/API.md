# API contract
Interactive OpenAPI documentation at /docs; machine-readable schema /openapi.json. JSON responses unless otherwise noted. All endpoints except /health, /docs and schema require X-API-Key.

| Method and path | Input | Output |
| --- | --- | --- |
| GET /health | none | liveness |
| GET /capabilities | none | dependency presence and dataset availability |
| POST /validate-smiles | {"smiles":"CCO"} | canonical SMILES, descriptor fields and SVG |
| POST /molecular-properties | same | same calculation |
| POST /generate-3d-structure | same | molblock (3D Molfile text), method, convergence |
| POST /analyze | same | properties, conformer, explicit unavailable stages |
| POST /molecular-docking | {"smiles":"CCO","target":"configured-id"} | 202 job_id and poll path |
| GET /analysis-status/{job_id} | none | queued/running/complete/failed/unavailable; result on completion |
| GET /brain-atlas | none | registered region IDs, centroids in mm and metadata |
| GET /brain-atlas/mesh/{region} | integer ID | vertices in mm and zero-based triangle indices |
| GET /receptor-distribution?target=DRD2 | target label | dataset values by region, modality, unit, source |
| GET /lookup/{source}?identifier=... | source enum and ID | source record / not_found |
| POST /simulate-pharmacokinetics | all explicit assumptions below | normalized time series |

Sources and accepted identifiers: pubchem (compound name); chembl (molecule ChEMBL ID); chembl_activity (same; first 100 records); uniprot (accession); pdb (PDB entry ID); alphafold (UniProt accession); allen (numeric structure ID). Allen lookup returns anatomical structure metadata, not receptor expression. Lookup calls expose the search identifier to the third-party database. Do not submit confidential structures or sensitive personal information.

Example PK body (synthetic mathematical test, not actual drug values):
```json
{"ka_per_h":1,"ke_per_h":0.2,"volume_l":1,"bioavailability":1,"brain_plasma_ratio":0.5,"brain_equilibration_per_h":0.4,"duration_h":24,"points":101}
```
With initial gut amount normalized to 1, plasma amount A satisfies A'=F*ka*gut-ke*A; gut'=-ka*gut; brain effect concentration B'=k*(Kp*A/V-B). This is not a mass-balanced brain model. All values are assumptions; hour units, and concentration is normalized units/L. No dosing, measured concentrations or occupancy are inferred.

Status codes: 401 missing/incorrect key, 422 invalid input, 429 queue full, 503 external data/library unavailable, 404 expired job. For missing database records the lookup returns 200 with evidence=not_found; do not treat that as SMILES failure. For /analyze a valid 2D result can coexist with an unavailable 3D stage.

Evidence labels: computed, computed_from_atlas, external_dataset, external_database_record, assumption_based_scenario, unavailable, not_found. Preserve labels and limitations in UI. Do not map docking scores directly to receptor activity or use anatomical overlays as a drug concentration map.
