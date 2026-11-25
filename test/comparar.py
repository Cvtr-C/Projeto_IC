from datetime import datetime
from pathlib import Path
import re
import numpy as np
import pandas as pd
import pydicom
import nibabel as nib

BASE = Path(r"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC")
SAIDA_CSV = BASE / "csv" / "verificacoes"
TOL_VOXEL = 1e-3  # mm
TOL_HU = 1.0  # unidades HU

CHECKS_4_3 = ["ok_fatias", "ok_ordem"]
CHECKS_4_4 = ["ok_dim", "ok_orient", "ok_eixos", "ok_voxel"]
CHECKS_4_5 = ["ok_hu", "ok_pixels"]


def agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------- localizar as séries de CT ----------
def listar_series(pasta, recursivo):
    """{serie_uid: [arquivos]} só de CT, lendo apenas os cabeçalhos."""
    achados = Path(pasta).rglob("*") if recursivo else Path(pasta).glob("*")
    series = {}
    for f in achados:
        if not f.is_file():
            continue
        try:
            ds = pydicom.dcmread(f, stop_before_pixels=True)
        except Exception:
            continue
        if ds.get("Modality") == "CT":
            series.setdefault(ds.get("SeriesInstanceUID"), []).append(f)
    return series


def casos_dicom(i):
    """dicom-0 a dicom-3: usa o dicom_series.csv que você já gerou."""
    tabela = pd.read_csv(
        BASE / "csv" / f"dicom-{i}" / "dicom_series.csv", dtype={"paciente": str}
    )
    tabela = tabela[tabela["modalidade"] == "CT"]
    for _, s in tabela.iterrows():
        yield {
            "origem": f"dicom-{i}",
            "split": "",
            "id": s["paciente"],
            "arquivos": listar_series(s["pasta"], False).get(s["serie_uid"], []),
            "pasta_nii": BASE / "NIfTi" / f"NIfTi-{i}" / s["paciente"],
            "prefixo": f"{s['paciente']}_",
        }


def casos_dataset():
    """dataset: train/val/test + UID do estudo, séries descobertas pelo cabeçalho."""
    summary = pd.read_csv(BASE / "csv" / "dataset" / "summary.csv", dtype={"name": str})
    raiz = BASE / "DICOM" / "dataset" / "dataset"
    for _, s in summary.iterrows():
        for uid, arquivos in listar_series(raiz / s["part"] / s["name"], True).items():
            yield {
                "origem": "dataset",
                "split": s["part"],
                "id": s["name"],
                "arquivos": arquivos,
                "pasta_nii": BASE / "NIfTi" / "NIfTi-4" / s["part"] / s["name"],
                "prefixo": "",
            }


def todos_os_casos():
    for i in range(4):
        yield from casos_dicom(i)
    yield from casos_dataset()


# ---------- o que o NIfTI deveria ter (lado DICOM) ----------
def ler_dicom(arquivos):
    cabs = [(f, pydicom.dcmread(f, stop_before_pixels=True)) for f in arquivos]

    iop = np.array(cabs[0][1].ImageOrientationPatient, dtype=float)
    normal = np.cross(iop[:3], iop[3:])

    def posicao(d):
        return float(np.dot(normal, np.array(d.ImagePositionPatient, dtype=float)))

    cabs.sort(key=lambda c: posicao(c[1]))
    dz = np.diff([posicao(d) for _, d in cabs])

    d0 = cabs[0][1]
    spacings = {tuple(float(x) for x in d.PixelSpacing) for _, d in cabs}
    dy, dx = next(iter(spacings))

    # lê os pixels fatia a fatia e guarda só as estatísticas
    meio = len(cabs) // 2
    medias, mins, maxs = [], [], []
    for k, (f, _) in enumerate(cabs):
        ds = pydicom.dcmread(f)
        h = ds.pixel_array * float(ds.get("RescaleSlope", 1)) + float(
            ds.get("RescaleIntercept", 0)
        )
        medias.append(float(h.mean()))
        mins.append(float(h.min()))
        maxs.append(float(h.max()))
        if k == meio:
            fatia_meio = h

    return {
        "n_fatias": len(cabs),
        "linhas": int(d0.Rows),
        "colunas": int(d0.Columns),
        "serie_num": int(d0.SeriesNumber),
        "spacings_distintos": len(spacings),
        "voxel": (dx, dy, float(np.median(dz))),
        "dz_desvio": float(dz.std()),
        "hu_min": min(mins),
        "hu_max": max(maxs),
        "medias_fatias": medias,
        "idx_meio": meio,
        "fatia_meio": fatia_meio,
        "eixos": np.abs(np.column_stack([iop[:3], iop[3:], normal])).argmax(axis=0),
    }


def achar_nifti(pasta_nii, prefixo, serie_num):
    padrao = re.compile(rf"{re.escape(prefixo)}{serie_num}(?!\d).*\.nii\.gz")
    return [a for a in pasta_nii.glob("*.nii.gz") if padrao.fullmatch(a.name)]


# ---------- as checagens (lado NIfTI) ----------
def verificar(arq, esp):
    linha = {
        "arquivo": arq.name,
        "corrigido_tilt_eq": "_Tilt" in arq.name or "_Eq" in arq.name,
    }
    try:
        img = nib.load(arq)
        vol = img.get_fdata().astype(np.float32)
    except Exception as e:
        linha["erro"] = f"NIfTi: {type(e).__name__}"
        return linha

    zooms = img.header.get_zooms()[:3]
    orient = "".join(nib.aff2axcodes(img.affine))

    # 4.3 cortes agrupados corretamente
    linha["ok_fatias"] = vol.ndim == 3 and vol.shape[2] == esp["n_fatias"]
    linha["ordem_invertida"] = False
    if linha["ok_fatias"]:
        m_nii = vol.mean(axis=(0, 1), dtype=np.float64)
        m_dcm = np.array(esp["medias_fatias"])
        mesma = np.allclose(m_nii, m_dcm, atol=0.01)
        inversa = np.allclose(m_nii, m_dcm[::-1], atol=0.01)
        linha["ok_ordem"] = bool(mesma or inversa)
        linha["ordem_invertida"] = bool(inversa and not mesma)
    else:
        linha["ok_ordem"] = False
    linha["ok_uniforme"] = bool(  # aviso sobre o DICOM de origem, fora do ok_4_3
        esp["spacings_distintos"] == 1 and esp["dz_desvio"] < 1e-2
    )

    # 4.4 dimensões, orientação e espaçamento
    linha["ok_dim"] = bool(vol.shape[:2] == (esp["colunas"], esp["linhas"]))
    linha["ok_voxel"] = bool(np.allclose(zooms, esp["voxel"], atol=TOL_VOXEL))
    linha["orientacao"] = orient
    linha["ok_orient"] = orient in ("LAS", "RAS") and bool(
        np.isfinite(img.affine).all()
    )
    eixos_nii = np.abs(img.affine[:3, :3]).argmax(axis=0)
    linha["ok_eixos"] = bool((eixos_nii == esp["eixos"]).all())

    # 4.5 HU preservados
    linha["ok_hu"] = bool(
        abs(vol.min() - esp["hu_min"]) <= TOL_HU
        and abs(vol.max() - esp["hu_max"]) <= TOL_HU
    )
    linha["hu_nifti"] = (float(vol.min()), float(vol.max()))
    linha["hu_dicom"] = (esp["hu_min"], esp["hu_max"])

    linha["flip_inplano"] = ""
    linha["ok_pixels"] = False
    if linha["ok_fatias"] and linha["ok_ordem"] and linha["ok_dim"]:
        m = esp["idx_meio"]
        k = esp["n_fatias"] - 1 - m if linha["ordem_invertida"] else m
        dcm = esp["fatia_meio"].T
        variantes = {
            "identidade": dcm,
            "flip_j": dcm[:, ::-1],
            "flip_i": dcm[::-1, :],
            "flip_ij": dcm[::-1, ::-1],
        }
        achou = [
            n for n, v in variantes.items() if np.allclose(vol[:, :, k], v, atol=TOL_HU)
        ]
        esperado = {"LAS": "flip_j", "RAS": "flip_ij"}.get(orient)
        linha["flip_inplano"] = achou[0] if achou else "sem_correspondencia"
        linha["ok_pixels"] = esperado in achou

    linha["ok_4_3"] = all(linha[c] for c in CHECKS_4_3)
    linha["ok_4_4"] = all(linha[c] for c in CHECKS_4_4)
    linha["ok_4_5"] = all(linha[c] for c in CHECKS_4_5)
    return linha


# ---------- laço principal ----------
inicio = datetime.now()
resultados = []

for n, caso in enumerate(todos_os_casos(), start=1):
    base = {
        "created_at": agora(),
        **{k: caso[k] for k in ("origem", "split", "id")},
    }
    print(f"[{n}] {base['origem']} {base['split']} {base['id']}")

    try:
        esp = ler_dicom(caso["arquivos"])
    except Exception as e:
        resultados.append({**base, "erro": f"DICOM: {type(e).__name__}"})
        continue

    arqs = achar_nifti(caso["pasta_nii"], caso["prefixo"], esp["serie_num"])
    if not arqs:
        resultados.append(
            {
                **base,
                "serie_num": esp["serie_num"],
                "n_nifti": 0,
                "erro": "NIfTi não encontrado",
            }
        )
        continue

    for arq in arqs:  # verifica TODOS os NIfTI da série
        resultados.append(
            {
                **base,
                "serie_num": esp["serie_num"],
                "n_nifti": len(arqs),
                **verificar(arq, esp),
            }
        )

# ---------- salvar e resumir ----------
df = pd.DataFrame(resultados)
SAIDA_CSV.mkdir(parents=True, exist_ok=True)
caminho = SAIDA_CSV / f"verificacao_{inicio:%Y%m%d_%H%M%S}.csv"
df.to_csv(caminho, index=False)

print(f"\nSalvo em: {caminho}")
print(f"Duração: {datetime.now() - inicio} | linhas: {len(df)}")

if "erro" in df:
    print("\nErros:")
    print(df["erro"].value_counts())

grupos = [c for c in ("ok_4_3", "ok_4_4", "ok_4_5") if c in df]
if grupos and "corrigido_tilt_eq" in df:
    df[grupos] = df[grupos].astype(float)
    print("\nFração que passou, por origem e tipo de arquivo:")
    print(df.groupby(["origem", "corrigido_tilt_eq"])[grupos].mean())
