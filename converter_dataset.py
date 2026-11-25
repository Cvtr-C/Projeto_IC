import pandas as pd
from pathlib import Path
import subprocess

BASE = Path(r"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC")
RAIZ = BASE / "DICOM" / "dataset" / "dataset"
SAIDA = BASE / "NIfti" / "NIfTi-4"

summary = pd.read_csv(BASE / "csv" / "dataset" / "summary.csv", dtype={"name": str})

for _, s in summary.iterrows():
    pasta = RAIZ / s["part"] / s["name"]
    destino = SAIDA / s["part"] / s["name"]

    if not pasta.exists():
        print(f"[{s['part']}] {s['name']} pasta não encontrada")
        continue

    destino.mkdir(parents=True, exist_ok=True)

    r = subprocess.run(
        [
            "dcm2niix",
            "-z",
            "y",
            "-b",
            "y",
            "-f",
            "%s",
            "-o",
            str(destino),
            str(pasta),
        ],
        capture_output=True,
        text=True,
    )

    gerados = list(destino.glob("*.nii.gz"))
    if r.returncode == 0 and gerados:
        print(f"[{s['part']}]", s["name"], "OK", len(gerados), "arquivo(s)")
    else:
        print(f"[{s['part']}]", s["name"], "ERRO", r.returncode)
        print(r.stdout[-400:], r.stderr[-400:])
