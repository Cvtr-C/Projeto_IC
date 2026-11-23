import pydicom
from pathlib import Path
import pandas as pd
import numpy as np

for i in range(5):
    if i < 4:
        Raiz = Path(
            rf"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC\DICOM\dicom-{i}"
        )
    else:
        Raiz = Path(
            rf"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC\DICOM\dataset"
        )

    linhas = []

    for f in Raiz.rglob("*"):

        if not f.is_file():
            continue

        if f.parent.name != "CT":
            continue

        try:
            ds = pydicom.dcmread(f)
            slope = float(ds.get("RescaleSlope", 1))
            inter = float(ds.get("RescaleIntercept", 0))
            hu = ds.pixel_array * slope + inter
        except Exception as e:
            print(f"Ignorado: {f} ({type(e).__name__})")
            continue

        linhas.append(
            {
                "pasta": str(f.parent),
                "arquivo": f.name,
                "paciente": ds.get("PatientID", ""),
                "modalidade": ds.get("Modality", ""),
                "serie_uid": ds.get("SeriesInstanceUID", ""),
                "serie_num": ds.get("SeriesNumber", ""),
                "descricao": ds.get("SeriesDescription", ""),
                "espessura": ds.get("SliceThickness", ""),
                "slope": slope,
                "intercept": inter,
                "hu_min": float(hu.min()),
                "hu_max": float(hu.max()),
                "hu_media": float(hu.mean()),
            }
        )

    df = pd.DataFrame(linhas)

    if i < 4:
        df.to_csv(
            rf"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC\csv\dicom-{i}\dicom.csv",
            index=False,
        )
    else:
        df.to_csv(
            rf"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC\csv\dataset\dicom.csv",
            index=False,
        )

    series = (
        df.groupby(
            [
                "paciente",
                "serie_uid",
                "modalidade",
                "descricao",
                "pasta",
            ]
        )
        .agg(
            n_fatias=("arquivo", "count"),
            slope=("slope", "first"),
            intercept=("intercept", "first"),
            slope_distintos=("slope", "nunique"),
            intercept_distintos=("intercept", "nunique"),
            hu_min=("hu_min", "min"),
            hu_max=("hu_max", "max"),
            hu_media=("hu_media", "mean"),
        )
        .reset_index()
    )

    if i < 4:
        series.to_csv(
            rf"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC\csv\dicom-{i}\dicom_series.csv",
            index=False,
        )
    else:
        series.to_csv(
            rf"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC\csv\dataset\dicom_series.csv",
            index=False,
        )

    print(series.groupby("modalidade").size())
    print(series.head(20))
