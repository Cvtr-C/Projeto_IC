from pathlib import Path
import pydicom
import nibabel as nib
import numpy as np
import pandas as pd
import re

Base = Path(r"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC")
TOL_VOXEL = 1e-3
TOL_HU = 1.0


def ler_dicom(pasta, serie_uid):
    fatias = []
    for f in Path(pasta).glob("*.dcm"):
        ds = pydicom.dcmread(f)
        if ds.get("SeriesInstanceUID") == serie_uid:
            fatias.append(ds)

    iop = np.array(fatias[0].ImageOrientationPatient, dtype=float)
    normal = np.cross(iop[:3], iop[3:])
    fatias.sort(
        key=lambda d: np.dot(normal, np.array(d.ImagePositionPatient, dtype=float))
    )
    pos = np.sort(
        [np.dot(normal, np.array(d.ImagePositionPatient, dtype=float)) for d in fatias]
    )
    dz = np.diff(pos)

    spacings = {tuple(float(x) for x in d.PixelSpacing) for d in fatias}
    dy, dx = next(iter(spacings))

    hus = [
        d.pixel_array * float(d.RescaleSlope) + float(d.RescaleIntercept)
        for d in fatias
    ]

    return {
        "n_fatias": len(fatias),
        "linhas": int(fatias[0].Rows),
        "colunas": int(fatias[0].Columns),
        "serie_num": fatias[0].SeriesNumber,
        "spacings_distintos": len(spacings),
        "voxel": (dx, dy, float(np.median(dz))),
        "dz_desvio": float(dz.std()),
        "hu_min": float(min(h.min() for h in hus)),
        "hu_max": float(max(h.max() for h in hus)),
        "hu_medio": [float(h.mean()) for h in hus],
        "eixos": np.abs(np.column_stack([iop[:3], iop[3:], normal])).argmax(axis=0),
    }


def achar_nifti(pasta_paciente, paciente, serie_num):
    padrao = re.compile(rf"{re.escape(paciente)}_{serie_num}(?!\d).*\.nii\.gz")
    return [a for a in pasta_paciente.glob("*.nii.gz") if padrao.fullmatch(a.name)]


resultados = []

for i in range(4):
    series = pd.read_csv(
        Base / "csv" / f"dicom-{i}" / "dicom_series.csv", dtype={"paciente": str}
    )
    series = series[series["modalidade"] == "CT"]

    for _, s in series.iterrows():
        linha = {"origem": f"dicom-{i}", "paciente": s["paciente"], "pasta": s["pasta"]}

        try:
            esp = ler_dicom(s["pasta"], s["serie_uid"])
        except Exception as e:
            linha["erro"] = f"DICOM: {type(e).__name__}"
            resultados.append(linha)
            continue

        pasta_nii = Base / "NIfTi" / f"NIfTi-{i}" / s["paciente"]
        arqs = achar_nifti(pasta_nii, s["paciente"], esp["serie_num"])

        linha["n_nifti"] = len(arqs)
        if len(arqs) == 0:
            linha["erro"] = "NIfTi não encontrado"
            resultados.append(linha)
            continue

        try:
            img = nib.load(arqs[0])
            vol = img.get_fdata().astype(np.float32)
        except Exception as e:
            linha["erro"] = f"NIfTi: {type(e).__name__}"
            resultados.append(linha)
            continue

        zooms = img.header.get_zooms()[:3]

        orient = "".join(nib.aff2axcodes(img.affine))

        linha["arquivo"] = arqs[0].name
        linha["corrigido_tilt_eq"] = "Tilt" in arqs[0].name or "Eq" in arqs[0].name

        linha["ok_fatias"] = vol.ndim == 3 and vol.shape[2] == esp["n_fatias"]
        if linha["ok_fatias"]:
            m_nii = vol.mean(axis=(0, 1))
            m_dcm = np.array(esp["hu_medio"])
            mesma = np.allclose(m_nii, m_dcm, atol=0.01)
            inversa = np.allclose(m_nii, m_dcm[::-1], atol=0.01)
            linha["ok_ordem"] = bool(mesma or inversa)
            linha["ordem_invertida"] = bool(inversa and not mesma)
        else:
            linha["ok_ordem"] = False

        linha["ok_dim"] = vol.shape[:2] == (esp["colunas"], esp["linhas"])

        linha["ok_voxel"] = bool(np.allclose(zooms, esp["voxel"], atol=TOL_VOXEL))

        linha["orientacao"] = orient
        linha["ok_orient"] = orient in ("LAS", "RAS") and bool(
            np.isfinite(img.affine).all()
        )

        linha["ok_uniforme"] = (
            esp["spacings_distintos"] == 1 and esp["dz_desvio"] < 1e-2
        )

        linha["ok_hu"] = bool(
            abs(vol.min() - esp["hu_min"]) <= TOL_HU
            and abs(vol.max() - esp["hu_max"]) <= TOL_HU
        )
        linha["hu_nifti"] = (float(vol.min()), float(vol.max()))
        linha["hu_dicom"] = (esp["hu_min"], esp["hu_max"])

        eixos_nii = np.abs(img.affine[:3, :3]).argmax(axis=0)
        linha["ok_eixos"] = bool((eixos_nii == esp["eixos"]).all())

        resultados.append(linha)

df = pd.DataFrame(resultados)
df.to_csv(Base / "csv" / "verificacoes" / "verificacao.csv", index=False)
print(df.filter(like="ok_").astype(float).mean())
