from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from uuid import uuid4
import importlib.util
import os
import secrets
import time
from typing import Literal
from fastapi import FastAPI, Depends, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from . import science, lookup

app=FastAPI(title="Molecular Brain Research API",version="0.1.0",
    description="Research only. Unknown effects remain unavailable. No clinical or dosing recommendations.")
def auth(x_api_key: str|None=Header(default=None)):
    key=os.getenv("API_KEY","")
    if len(key)<24: raise HTTPException(503,"Set API_KEY to at least 24 random characters")
    if not secrets.compare_digest((x_api_key or "").encode(),key.encode()):
        raise HTTPException(401,"Invalid API key")

@app.exception_handler(science.Unavailable)
async def unavailable(request,exc):
    return JSONResponse(status_code=503,content={"evidence":"unavailable","detail":str(exc)})

@app.exception_handler(ValueError)
async def invalid(request,exc):
    return JSONResponse(status_code=422,content={"detail":str(exc)})

@app.exception_handler(ImportError)
async def missing(request,exc):
    return JSONResponse(status_code=503,content={"evidence":"unavailable","detail":"Required scientific dependency is missing"})

@app.get("/health")
def health():
    return {"status":"ok","version":"0.1.0"}

@app.get("/capabilities",dependencies=[Depends(auth)])
def capabilities():
    return {"libraries":{x:importlib.util.find_spec(x) is not None for x in ["rdkit","vina","meeko","nibabel","nilearn","scipy","skimage"]},
            "configured_receptors":list(science.catalog()),
            "atlas_files_present":all((science.root()/f).exists() for f in ("atlas.nii.gz","atlas.json")),
            "distribution_file_present":(science.root()/"receptor_distribution.csv").exists(),
            "note":"Presence checks, not scientific validation.",
            "target_prediction":"unavailable: requires validated models",
            "bbb_admet_prediction":"unavailable: requires validated models"}

class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
class Smiles(Strict):
    smiles:str=Field(min_length=1,max_length=2000)
class Dock(Smiles):
    target:str=Field(min_length=1,max_length=80)
class PK(Strict):
    ka_per_h:float=Field(gt=0,le=10)
    ke_per_h:float=Field(gt=0,le=10)
    volume_l:float=Field(gt=0.01,le=10000)
    bioavailability:float=Field(ge=0,le=1)
    brain_plasma_ratio:float=Field(ge=0,le=100)
    brain_equilibration_per_h:float=Field(gt=0,le=10)
    duration_h:float=Field(gt=0,le=168)
    points:int=Field(default=101,ge=2,le=1000)

protected=[Depends(auth)]
@app.post("/validate-smiles",dependencies=protected)
@app.post("/molecular-properties",dependencies=protected)
def validate(p:Smiles): return science.describe(p.smiles)

@app.post("/generate-3d-structure",dependencies=protected)
def structure(p:Smiles): return science.conformer(p.smiles)

@app.post("/analyze",dependencies=protected)
def analyze(p:Smiles):
    result={"properties":science.describe(p.smiles)}
    try: result["conformer"]=science.conformer(p.smiles)
    except (ValueError,science.Unavailable,ImportError) as e:
        result["conformer"]={"evidence":"unavailable","detail":str(e)}
    for stage in ("target_prediction","bbb_admet","brain_effect","clinical_outcomes"):
        result[stage]={"evidence":"unavailable","detail":"No validated model or experimental evidence provided"}
    return result

@app.post("/simulate-pharmacokinetics",dependencies=protected)
def simulate(p:PK): return science.pk(p)

@app.get("/brain-atlas",dependencies=protected)
def brain(): return science.atlas_regions()

@app.get("/brain-atlas/mesh/{region}",dependencies=protected)
def brain_mesh(region:int): return science.mesh(region)

@app.get("/receptor-distribution",dependencies=protected)
def dist(target:str=Query(min_length=1,max_length=80)): return science.distribution(target)

@app.get("/lookup/{source}",dependencies=protected)
def database(source:Literal["pubchem","chembl","chembl_activity","uniprot","pdb","alphafold","allen"],
             identifier:str=Query(min_length=1,max_length=150)):
    return lookup.lookup(source,identifier)

# Bounded, single-process prototype job queue; no durable storage.
executor=ThreadPoolExecutor(max_workers=1)
lock=Lock()
jobs={}
def execute(ident,p):
    with lock: jobs[ident]["state"]="running"
    try: result=science.dock(p.smiles,p.target)
    except (ValueError,science.Unavailable,ImportError) as exc:
        with lock: jobs[ident].update(state="unavailable" if isinstance(exc,(science.Unavailable,ImportError)) else "failed",detail=str(exc),finished=time.time())
    except Exception:
        with lock: jobs[ident].update(state="failed",detail="Docking engine error; inspect server logs",finished=time.time())
        raise
    else:
        with lock: jobs[ident].update(state="complete",result=result,finished=time.time())

@app.post("/molecular-docking",status_code=202,dependencies=protected)
def submit(p:Dock):
    if p.target not in science.catalog(): raise science.Unavailable("No curated receptor configured for target")
    science.molecule(p.smiles,single=True)
    with lock:
        for ident in list(jobs):
            if jobs[ident].get("finished",time.time())<time.time()-1800: del jobs[ident]
        if len(jobs)>=20 or sum(j["state"] in ("queued","running") for j in jobs.values())>=3:
            raise HTTPException(429,"Job queue full; retry later")
        ident=uuid4().hex
        jobs[ident]={"job_id":ident,"state":"queued"}
    executor.submit(execute,ident,p)
    return {"job_id":ident,"state":"queued","poll":"/analysis-status/"+ident}

@app.get("/analysis-status/{job_id}",dependencies=protected)
def status(job_id:str):
    with lock:
        if job_id not in jobs: raise HTTPException(404,"Unknown or expired job")
        return dict(jobs[job_id])
