import pandas as pd
from pathlib import Path
import subprocess

for i in range(5):
    SAIDA = Path(
        rf"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC\NIfti\NIfTi-{i}"
    )

    if i < 4:
        series = pd.read_csv(
            rf"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC\csv\dicom-{i}\dicom_series.csv",
            dtype={"paciente": str},
        )
    else:
        series = pd.read_csv(
            rf"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC\csv\dataset\dicom_series.csv",
            dtype={"paciente": str},
        )

    ct = series[series["modalidade"] == "CT"]
    ct = ct.drop_duplicates(subset=["paciente", "pasta"])

    for _, s in ct.iterrows():
        destino = SAIDA / s["paciente"]
        destino.mkdir(parents=True, exist_ok=True)

        r = subprocess.run(
            [
                "dcm2niix",
                "-z",
                "y",
                "-b",
                "y",
                "-d",
                "0",
                "-f",
                "%i_%s",
                "-o",
                str(destino),
                s["pasta"],
            ],
            capture_output=True,
            text=True,
        )

        gerados = list(destino.glob("*.nii.gz"))
        if r.returncode == 0 and gerados:
            print(f"[NIfTi={i}]", s["paciente"], "OK", len(gerados), "Arquivo(s)")
        else:
            print(f"[NIfTi={i}]", s["paciente"], "ERRO", r.returncode)
            print(r.stdout[-400:], r.stderr[-400:])
