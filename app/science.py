"""Scientific functions. No inferred efficacy, receptor function, or dosing advice."""
from pathlib import Path
import csv
import json
import math
import os
import tempfile
import numpy as np
from scipy.integrate import solve_ivp

class Unavailable(Exception):
    pass

def molecule(smiles, single=False):
    try:
        from rdkit import Chem
    except ImportError as e:
        raise Unavailable("RDKit is not installed") from e
    m = Chem.MolFromSmiles(smiles)
    if m is None or not m.GetNumAtoms():
        raise ValueError("Invalid SMILES")
    if m.GetNumAtoms() > 150:
        raise ValueError("Maximum 150 atoms")
    if single and len(Chem.GetMolFrags(m)) != 1:
        raise ValueError("A single connected molecule is required; disconnected mixtures are not hybrids")
    return m

def describe(smiles):
    m = molecule(smiles)
    from rdkit import Chem
    from rdkit.Chem import Descriptors, Lipinski, rdMolDescriptors, Draw
    fragments = len(Chem.GetMolFrags(m))
    return {"evidence":"computed", "canonical_smiles":Chem.MolToSmiles(m),
            "fragments":fragments,"connected":fragments==1,
            "kind":"connected_molecule" if fragments==1 else "disconnected_components",
            "formula":rdMolDescriptors.CalcMolFormula(m),
            "molecular_weight_g_mol":Descriptors.MolWt(m),
            "exact_mass_da":Descriptors.ExactMolWt(m),
            "logp_estimate":Descriptors.MolLogP(m),
            "tpsa_angstrom2":Descriptors.TPSA(m),
            "hbd":Lipinski.NumHDonors(m),"hba":Lipinski.NumHAcceptors(m),
            "rotatable_bonds":Lipinski.NumRotatableBonds(m),
            "formal_charge":Chem.GetFormalCharge(m),
            "svg":Draw.MolsToGridImage([m],molsPerRow=1,subImgSize=(400,300),useSVG=True),
            "limitations":"Graph descriptors; disconnected component totals are not properties of a bonded hybrid. LogP is estimated, not measured."}

def embed(smiles):
    m = molecule(smiles, single=True)
    from rdkit import Chem
    from rdkit.Chem import AllChem
    m=Chem.AddHs(m)
    p=AllChem.ETKDGv3()
    p.randomSeed=42
    p.numThreads=1
    if AllChem.EmbedMolecule(m,p)!=0:
        raise ValueError("3D embedding failed")
    method="none"
    convergence=None
    if AllChem.MMFFHasAllMoleculeParams(m):
        method="MMFF94"
        convergence=AllChem.MMFFOptimizeMolecule(m,maxIters=500)
    elif AllChem.UFFHasAllMoleculeParams(m):
        method="UFF"
        convergence=AllChem.UFFOptimizeMolecule(m,maxIters=500)
    return m,method,convergence

def conformer(smiles):
    from rdkit import Chem
    m,method,convergence=embed(smiles)
    return {"evidence":"computed","molblock":Chem.MolToMolBlock(m),
            "format":"mol","method":"ETKDGv3 + "+method,
            "converged": convergence==0 if convergence is not None else None,
            "limitations":"One generated conformer; not experimental geometry or a binding pose."}

def root():
    return Path(os.getenv("DATA_DIR","data")).resolve()

def catalog():
    p=root()/"receptors"/"catalog.json"
    return json.loads(p.read_text()) if p.exists() else {}

def dock(smiles,target):
    from rdkit import Chem
    try:
        from vina import Vina
        from meeko import MoleculePreparation, PDBQTWriterLegacy
    except ImportError as e:
        raise Unavailable("Vina/Meeko not installed") from e
    entry=catalog().get(target)
    if not entry: raise Unavailable("No curated prepared receptor and binding box configured for this target")
    directory=(root()/"receptors").resolve()
    receptor=(directory/entry["file"]).resolve()
    if not receptor.is_relative_to(directory) or not receptor.is_file():
        raise Unavailable("Prepared receptor PDBQT is missing")
    m,method,convergence=embed(smiles)
    if method=="none" or convergence!=0:
        raise ValueError("Ligand force-field optimization did not converge")
    setups=MoleculePreparation().prepare(m)
    ligand,ok,msg=PDBQTWriterLegacy.write_string(setups[0])
    if not ok: raise ValueError("Ligand preparation failed: "+msg)
    center,size=entry["center"],entry["size"]
    if len(center)!=3 or len(size)!=3 or not all(math.isfinite(x) for x in center+size) or not all(0<x<=30 for x in size):
        raise ValueError("Invalid curated binding box")
    with tempfile.TemporaryDirectory() as td:
        v=Vina(sf_name="vina",cpu=1,seed=42,verbosity=0)
        v.set_receptor(str(receptor))
        v.set_ligand_from_string(ligand)
        v.compute_vina_maps(center=center,box_size=size)
        v.dock(exhaustiveness=4,n_poses=5)
        out=Path(td)/"poses.pdbqt"
        v.write_poses(str(out),n_poses=5,overwrite=True)
        scores=v.energies(n_poses=5)[:,0].tolist()
        return {"evidence":"computed","target":target,"source":entry["source"],
                "scores_kcal_mol":scores,"poses_pdbqt":out.read_text(),
                "box_center_angstrom":center,"box_size_angstrom":size,
                "limitations":"Docking scores are not measured affinities, receptor occupancy, functional effects or clinical outcomes. Validate using positive/negative controls."}

def atlas():
    try:
        import nibabel as nib
    except ImportError as e:
        raise Unavailable("NiBabel is not installed") from e
    p=root()/"atlas.nii.gz"; meta=root()/"atlas.json"
    if not p.exists() or not meta.exists():
        raise Unavailable("Install a registered label atlas using the supplied preparation script")
    info=json.loads(meta.read_text())
    img=nib.load(str(p))
    if len(img.shape)!=3 or np.prod(img.shape)>8_000_000:
        raise ValueError("Expected a bounded 3D discrete label image")
    vox=np.asarray(img.dataobj)
    if not np.isfinite(vox).all() or not np.all(vox==np.floor(vox)):
        raise ValueError("Atlas must contain discrete integer labels")
    return img,vox,info

def atlas_regions():
    import nibabel as nib
    img,vox,info=atlas()
    regions=[]
    for idx,name in info["labels"].items():
        if int(idx)==0: continue
        pts=np.argwhere(vox==int(idx))
        if len(pts):
            center=nib.affines.apply_affine(img.affine,pts.mean(axis=0))
            regions.append({"id":int(idx),"name":name,"centroid_mm":center.tolist(),"voxel_count":len(pts)})
    return {"evidence":"computed_from_atlas","source":info["source"],"space":info["space"],
            "regions":regions,"limitations":"Anatomical labels, not a drug distribution or receptor occupancy map."}

def mesh(region):
    import nibabel as nib
    from skimage.measure import marching_cubes
    img,vox,info=atlas()
    if region<=0 or str(region) not in info["labels"] or not np.any(vox==region):
        raise ValueError("Unknown atlas region")
    mask=np.pad((vox==region).astype(np.uint8),1)
    vertices,faces,_,_=marching_cubes(mask,level=.5,step_size=1)
    vertices=nib.affines.apply_affine(img.affine,vertices-1)
    if np.linalg.det(img.affine[:3,:3])<0: faces=faces[:,::-1]
    return {"evidence":"computed_from_atlas","region_id":region,"space":info["space"],
            "source":info["source"],"vertices_mm":vertices.tolist(),"faces":faces.tolist()}

def distribution(target):
    p=root()/"receptor_distribution.csv"
    if not p.exists(): raise Unavailable("No curated receptor distribution dataset installed")
    _,_,info=atlas()
    with p.open(newline="") as f:
        rows=[r for r in csv.DictReader(f) if r["target"].casefold()==target.casefold()]
    if not rows: raise Unavailable("No distribution data for target")
    vals=[]
    for r in rows:
        value=float(r["value"])
        if not math.isfinite(value) or r["region_id"] not in info["labels"] or r["space"]!=info["space"] or not r["source"] or not r["unit"] or not r["modality"]:
            raise ValueError("Invalid or unregistered receptor data")
        vals.append({**r,"region_id":int(r["region_id"]),"value":value})
    return {"evidence":"external_dataset","target":target,"regions":vals,"space":info["space"],
            "limitations":"Dataset values are not predicted drug exposure, target engagement, or functional activity."}

def pk(p):
    """Assumed first-order linear PK with a brain effect compartment. Normalized input."""
    times=np.linspace(0,p.duration_h,p.points)
    def ode(t,y):
        gut,plasma,brain=y
        concentration=plasma/p.volume_l
        return [-p.ka_per_h*gut,p.bioavailability*p.ka_per_h*gut-p.ke_per_h*plasma,
                p.brain_equilibration_per_h*(p.brain_plasma_ratio*concentration-brain)]
    solution=solve_ivp(ode,(0,p.duration_h),[1,0,0],t_eval=times,rtol=1e-7,atol=1e-10)
    if not solution.success: raise ValueError("Numerical integration failed")
    plasma=np.maximum(solution.y[1]/p.volume_l,0)
    brain=np.maximum(solution.y[2],0)
    return {"evidence":"assumption_based_scenario","parameters":p.model_dump(),
            "time_h":times.tolist(),"plasma_normalized_per_l":plasma.tolist(),
            "brain_normalized_per_l":brain.tolist(),
            "limitations":"Unit input only; no compound-specific parameters inferred. Not a human dose, clinical PK, measured BBB permeability, or efficacy. Brain is an effect compartment, not mass-balanced tissue."}
