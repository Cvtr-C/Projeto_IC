import pandas as pd
from pathlib import Path
import subprocess

BASE = Path(r"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC")
RAIZ = BASE / "DICOM"
SAIDA = BASE / "NIfTi"

for i in range(5):
    if i <= 3:
        summary = pd.read_csv(
            BASE / "csv" / f"dicom-{i}" / "dicom_series.csv", dtype={"paciente": str}
        )
        summary = summary.drop_duplicates(subset=["paciente", "pasta"])
    else:
        summary = pd.read_csv(
            BASE / "csv" / "dataset" / "summary.csv", dtype={"name": str}
        )

    for _, s in summary.iterrows():
        if i <= 3:
            pasta = Path(s["pasta"])
            destino = SAIDA / f"NIfTi-{i}" / s["paciente"]
            formato = "%i_%s"

            if not pasta.exists():
                print(f"{s['paciente']} pasta não encontrada")
                continue
        else:
            pasta = RAIZ / "dataset" / "dataset" / s["part"] / s["name"]
            destino = SAIDA / "NIfTi-4" / s["part"] / s["name"]
            formato = "%s"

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
                "-w",
                "1",
                "-f",
                formato,
                "-o",
                str(destino),
                str(pasta),
            ],
            capture_output=True,
            text=True,
        )

        gerados = list(destino.glob("*.nii.gz"))
        if i <= 3:
            if r.returncode == 0 and gerados:
                print(f"[{s['paciente']}]", "OK", len(gerados), "arquivo(s)")
            else:
                print(f"[{s['paciente']}]", "ERRO", r.returncode)
                print(r.stdout[-400:], r.stderr[-400:])
        else:
            if r.returncode == 0 and gerados:
                print(f"[{s['part']}]", s["name"], "OK", len(gerados), "arquivo(s)")
            else:
                print(f"[{s['part']}]", s["name"], "ERRO", r.returncode)
                print(r.stdout[-400:], r.stderr[-400:])
