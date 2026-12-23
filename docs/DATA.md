# Scientific data and validation

## Anatomical atlas
The backend expects data/atlas.nii.gz (3D discrete integer labels) and data/atlas.json with keys space, source, labels (mapping string integer IDs to anatomical names). For a first real cortical atlas:
```sh
docker run --rm -e DATA_DIR=/tmp/atlas molecular-brain-api python -m app.prepare_atlas
```
The command above demonstrates preparation but Docker deletes output at exit. To retain files, use an admin container with a writable mount (ensure user UID 10001 has permission):
```sh
docker run --rm -e DATA_DIR=/atlas -v "$(pwd)/data:/atlas" molecular-brain-api python -m app.prepare_atlas
```
On Windows PowerShell, use ${PWD} in the mount expression. Rebuild image with data after checking dataset permissions. The script downloads the Harvard-Oxford cortical maximum-probability atlas via Nilearn in MNI152 space. It does not include subcortical labels or brainstem nuclei. A separate registered atlas with those labels can replace it; only combine atlases after explicit registration and ID reconciliation. Mesh vertices use the input NIfTI world affine (mm), not arbitrary model coordinates. A frontend can construct indexed Three.js BufferGeometry from vertices and faces.

## Receptor distribution
No values are supplied. Prepare a CSV named data/receptor_distribution.csv with the following header:
```csv
target,region_id,value,unit,modality,source,space
```
Rows must use labels from the installed atlas, the same coordinate space, source citation/version, units and modality (PET binding, gene expression, etc.). A matching space string is not proof of registration: independently validate alignment and region averaging. Do not mix measurements or compare units without justification. Missing rows remain gray/unknown. Values depict the dataset, not the molecule.

## Docking
No receptor assets are supplied. An investigator must select appropriate protein conformations, resolve missing residues and cofactors, determine protonation and binding site, prepare rigid receptor PDBQT and validate the docking protocol against known ligands and decoys. RCSB and AlphaFold endpoints provide metadata; raw PDB structures are not docking-ready.
Place prepared receptor files in data/receptors and update catalog.json. Each key identifies a curated receptor model, and each entry must include:
- file: relative name of prepared receptor PDBQT
- source: accession and preparation/provenance notes
- center: 3 binding pocket coordinates in Å
- size: 3 box dimensions in Å (each 0–30)

Empty catalog is intentional. The engine prepares a single ligand conformer with RDKit and Meeko and runs Vina with one CPU, deterministic seed and limited exhaustiveness for prototyping. Heterogeneous scoring, stereochemistry, tautomer/protonation state, receptor flexibility and controls need scientific review. Do not use scores as binding constants or rankings across unrelated proteins. Docking is not a functional assay.

References:
- https://www.rdkit.org/docs/GettingStartedInPython.html
- https://autodock-vina.readthedocs.io/en/latest/docking_python.html
- https://meeko.readthedocs.io/
- https://nilearn.github.io/stable/modules/description/harvard_oxford.html
- https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest
- https://www.ebi.ac.uk/chembl/api/data/docs
- https://www.uniprot.org/help/api
- https://data.rcsb.org/
- https://alphafold.ebi.ac.uk/api-docs
- https://help.brain-map.org/display/api/Allen+Brain+Atlas+API
