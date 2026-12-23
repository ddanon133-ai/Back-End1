"""Run offline/admin-side in the image with network access; never on a public request."""
from pathlib import Path
import json
from nilearn.datasets import fetch_atlas_harvard_oxford
import nibabel as nib
from .science import root

def main():
    dest=root()
    dest.mkdir(parents=True,exist_ok=True)
    atlas=fetch_atlas_harvard_oxford("cort-maxprob-thr25-2mm")
    img=atlas.maps if isinstance(atlas.maps,nib.spatialimages.SpatialImage) else nib.load(atlas.maps)
    nib.save(img,dest/"atlas.nii.gz")
    (dest/"atlas.json").write_text(json.dumps({
        "space":"MNI152","source":"Harvard-Oxford cortical max-probability 25% 2mm via Nilearn",
        "labels":{str(i):str(label) for i,label in enumerate(atlas.labels)}},indent=2))
if __name__=="__main__": main()
