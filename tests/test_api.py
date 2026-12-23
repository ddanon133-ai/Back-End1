import os
import unittest
from unittest.mock import patch
from importlib.util import find_spec
from fastapi.testclient import TestClient
from app.main import app
from app import science

class API(unittest.TestCase):
    def setUp(self):
        self.key="unit-test-secret-not-for-production"
        self.env=patch.dict(os.environ,{"API_KEY":self.key})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client=TestClient(app)
        self.h={"X-API-Key":self.key}
    def test_health(self):
        self.assertEqual(self.client.get("/health").status_code,200)
    def test_auth(self):
        self.assertEqual(self.client.get("/capabilities").status_code,401)
        self.assertEqual(self.client.get("/capabilities",headers=self.h).status_code,200)
    def test_pk(self):
        p={"ka_per_h":1,"ke_per_h":0.2,"volume_l":1,"bioavailability":1,
           "brain_plasma_ratio":0.5,"brain_equilibration_per_h":0.4,"duration_h":24}
        r=self.client.post("/simulate-pharmacokinetics",json=p,headers=self.h)
        self.assertEqual(r.status_code,200,r.text)
        d=r.json()
        self.assertEqual(d["evidence"],"assumption_based_scenario")
        self.assertEqual(d["plasma_normalized_per_l"][0],0)
        self.assertGreater(max(d["brain_normalized_per_l"]),0)
        p["bioavailability"]=0
        self.assertEqual(max(self.client.post("/simulate-pharmacokinetics",json=p,headers=self.h).json()["plasma_normalized_per_l"]),0)
        p["ke_per_h"]=-1
        self.assertEqual(self.client.post("/simulate-pharmacokinetics",json=p,headers=self.h).status_code,422)
    def test_missing_receptor(self):
        with patch.object(science,"catalog",return_value={}):
            r=self.client.post("/molecular-docking",json={"smiles":"CCO","target":"DRD2"},headers=self.h)
        self.assertEqual(r.status_code,503)
        self.assertEqual(r.json()["evidence"],"unavailable")
    def test_lookup_passthrough(self):
        with patch("app.lookup.lookup",return_value={"evidence":"not_found"}) as mock:
            r=self.client.get("/lookup/pubchem?identifier=hypothetical",headers=self.h)
        self.assertEqual(r.json()["evidence"],"not_found")
        mock.assert_called_once_with("pubchem","hypothetical")
    @unittest.skipUnless(find_spec("rdkit"),"RDKit unavailable")
    def test_molecule(self):
        for s,status in [("CCO",200),("bad_smiles",422)]:
            r=self.client.post("/validate-smiles",json={"smiles":s},headers=self.h)
            self.assertEqual(r.status_code,status,r.text)
        d=self.client.post("/molecular-properties",json={"smiles":"CCO"},headers=self.h).json()
        self.assertEqual(d["formula"],"C2H6O")
        self.assertAlmostEqual(d["molecular_weight_g_mol"],46.069,places=2)
    @unittest.skipUnless(find_spec("rdkit"),"RDKit unavailable")
    def test_hybrid_and_conformer(self):
        r=self.client.post("/analyze",json={"smiles":"CCO.CN"},headers=self.h)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["properties"]["fragments"],2)
        self.assertEqual(r.json()["conformer"]["evidence"],"unavailable")
        r=self.client.post("/generate-3d-structure",json={"smiles":"CCO"},headers=self.h)
        self.assertEqual(r.status_code,200,r.text)
        self.assertIn("M  END",r.json()["molblock"])

if __name__=="__main__": unittest.main()
