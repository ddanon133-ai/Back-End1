import unittest, tempfile, json, os
from pathlib import Path
from unittest.mock import patch
from importlib.util import find_spec
from app import science

@unittest.skipUnless(find_spec("nibabel") and find_spec("skimage"),"Atlas packages unavailable")
class Atlas(unittest.TestCase):
    def test_affine_and_mesh(self):
        import numpy as np
        import nibabel as nib
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{"DATA_DIR":td}):
            d=Path(td)
            a=np.zeros((8,8,8),dtype=np.int16)
            a[2:5,2:5,2:5]=1
            affine=np.diag([2,2,2,1])
            nib.save(nib.Nifti1Image(a,affine),d/"atlas.nii.gz")
            (d/"atlas.json").write_text(json.dumps({"space":"synthetic","source":"test fixture","labels":{"0":"background","1":"test"}}))
            self.assertEqual(science.atlas_regions()["regions"][0]["centroid_mm"],[6,6,6])
            mesh=science.mesh(1)
            self.assertTrue(mesh["faces"])
            self.assertTrue(mesh["vertices_mm"])
