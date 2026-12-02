from pathlib import Path
import nibabel as nib
import matplotlib.pyplot as plt

BASE = Path(r"C:\Users\Carlos Vitor\OneDrive\Área de Trabalho\Project IC")
ARQUIVO = BASE / "NIfTi" / "NIfTi-0" / "0019983" / "0019983_2.nii.gz"


def view_tudo():
    n = vol.shape[2]
    colunas = 6
    linhas = -(-n // colunas)

    fig, axs = plt.subplots(linhas, colunas, figsize=(15, 8))

    for k, ax in enumerate(axs.ravel()):
        ax.axis("off")
        if k < n:
            ax.imshow(vol[:, :, k].T, cmap="gray", vmin=0, vmax=80, origin="lower")
            ax.set_title(f"fatia {k}")

    plt.tight_layout()


def view_unique():
    fatia = vol[:, :, 2]

    plt.imshow(fatia.T, cmap="gray", vmin=0, vmax=80, origin="lower")
    plt.axis("off")


img = nib.as_closest_canonical(nib.load(ARQUIVO))
vol = img.get_fdata()

print("(1) - Tudo | (2) - Único")

esc = int(input("Digite o método que quer:"))

if esc == 1:
    view_tudo()
else:
    view_unique()

plt.show()
