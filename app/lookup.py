"""Fixed-host database calls, not AI-generated evidence."""
import httpx
from urllib.parse import quote
from .science import Unavailable

def lookup(source, identifier):
    q=quote(identifier,safe="")
    urls={
        "pubchem":f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{q}/property/MolecularFormula,MolecularWeight,CanonicalSMILES/JSON",
        "chembl":f"https://www.ebi.ac.uk/chembl/api/data/molecule/{q}.json",
        "chembl_activity":f"https://www.ebi.ac.uk/chembl/api/data/activity.json?molecule_chembl_id={q}&limit=100",
        "uniprot":f"https://rest.uniprot.org/uniprotkb/{q}.json",
        "pdb":f"https://data.rcsb.org/rest/v1/core/entry/{q}",
        "alphafold":f"https://alphafold.ebi.ac.uk/api/prediction/{q}",
        "allen":f"https://api.brain-map.org/api/v2/data/Structure/{q}.json",
    }
    url=urls[source]
    try:
        with httpx.Client(timeout=15,follow_redirects=False) as c:
            with c.stream("GET",url,headers={"Accept":"application/json"}) as response:
                if response.status_code==404:
                    return {"evidence":"not_found","source":source,"url":url,"data":None}
                response.raise_for_status()
                data=bytearray()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data)>4_000_000: raise Unavailable("Database response exceeds limit")
        import json
        return {"evidence":"external_database_record","source":source,"url":url,"data":json.loads(data),
                "limitations":"Retrieved record only; does not establish hybrid activity. ChEMBL activity is limited to first 100 records."}
    except (httpx.HTTPError,ValueError) as e:
        raise Unavailable("Database query failed or returned invalid JSON") from e
