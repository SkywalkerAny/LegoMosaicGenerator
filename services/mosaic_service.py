"""
SERVICE - MosaicService
========================
Gestisce la logica di costruzione del mosaico LEGO:
  - Creazione della matrice numpy dei mattoncini
  - Posizionamento (check_brick / write_brick)
  - Salvataggio matrice su CSV e pickle
  - Generazione immagine reticolo (genera_reticolo_matrice)
  - Ricostruzione immagine dalla matrice pickle (show_image_matrix)

NON conosce la UI. NON conosce i colori del dataset (ricevuti come input).
"""

import csv
import io
import os
import pickle
import random

import matplotlib
matplotlib.use("Agg")   # backend non interattivo: produce immagini senza aprire finestre
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd
from PIL import Image


class MosaicService:

    # ------------------------------------------------------------------ #
    #  CREAZIONE MATRICE                                                   #
    # ------------------------------------------------------------------ #

    def crea_matrice(self, img: Image.Image) -> np.ndarray:
        """
        Crea la matrice numpy dai pixel dell'immagine LEGO prototipo.
        Ogni cella è un dizionario con rgb, occupied, coords, marker, id,
        direction, brick_dimension.

        Args:
            img: immagine PIL con i colori già mappati ai colori LEGO

        Returns:
            np.ndarray (height x width) di dict
        """
        img_np         = np.array(img.convert("RGB"))
        height, width, _ = img_np.shape
        matrix         = np.empty((height, width), dtype=object)

        for y in range(height):
            for x in range(width):
                R, G, B = img_np[y, x]
                matrix[y, x] = {
                    "rgb":             (int(R), int(G), int(B)),
                    "occupied":        0,
                    "coords":          (x, y),
                    "marker":          0,
                    "id":              None,
                    "direction":       None,
                    "brick_dimension": None,
                }
        return matrix

    # ------------------------------------------------------------------ #
    #  POSIZIONAMENTO MATTONCINI                                           #
    # ------------------------------------------------------------------ #

    def _check_brick(self, mat: np.ndarray, x: int, y: int,
                     direction: int, brick_dimension: str, color: tuple) -> bool:
        """
        Verifica se un mattoncino può essere posizionato in (x, y).
        Controlla che le celle siano libere e abbiano lo stesso colore RGB.
        """
        nrow, ncol = mat.shape
        x_dim, y_dim = map(int, brick_dimension.split("x"))
        if direction != 0:
            x_dim, y_dim = y_dim, x_dim
        if x + x_dim > nrow or y + y_dim > ncol:
            return False
        for i in range(x_dim):
            for j in range(y_dim):
                if mat[x + i, y + j]["occupied"] == 1 or mat[x + i, y + j]["rgb"] != color:
                    return False
        return True

    def _write_brick(self, mat: np.ndarray, x: int, y: int,
                     direction: int, piece_id: str,
                     brick_dimension: str, color: tuple):
        """Scrive un mattoncino nella matrice marcando tutte le celle occupate."""
        if direction == 0:
            x_dim, y_dim = brick_dimension.split("x")
        else:
            y_dim, x_dim = brick_dimension.split("x")

        for i in range(int(x_dim)):
            for j in range(int(y_dim)):
                mat[x + i, y + j] = {
                    "rgb":             color,
                    "occupied":        1,
                    "coords":          (x, y),
                    "marker":          1 if (i == 0 and j == 0) else 0,
                    "id":              piece_id,
                    "direction":       direction,
                    "brick_dimension": brick_dimension,
                }

    def posiziona_mattoncini(self, matrix: np.ndarray,
                             datasetcolour: pd.DataFrame,
                             tolerance: int = 52) -> tuple:
        """
        Itera su ogni pixel non occupato e cerca il mattoncino LEGO
        più adatto (dimensione più grande disponibile per quel colore).

        Args:
            matrix: matrice numpy già inizializzata con i colori LEGO
            datasetcolour: DataFrame colori/forme disponibili
            tolerance: tolleranza RGB per la ricerca nel dataset

        Returns:
            (matrix aggiornata, n_pixel_non_allocati)
        """
        height, width = matrix.shape
        c_null = 0

        for x in range(height):
            for y in range(width):
                if matrix[x, y]["occupied"] == 1:
                    continue

                R, G, B = matrix[x, y]["rgb"]

                # Cerca mattoncini compatibili con il colore del pixel
                df_filtrato = datasetcolour.loc[
                    (datasetcolour["R"] >= R - tolerance) & (datasetcolour["R"] <= R + tolerance) &
                    (datasetcolour["G"] >= G - tolerance) & (datasetcolour["G"] <= G + tolerance) &
                    (datasetcolour["B"] >= B - tolerance) & (datasetcolour["B"] <= B + tolerance),
                    ["id", "dimensione"]
                ]
                dims = list(df_filtrato.itertuples(index=False, name=None))

                if not dims:
                    c_null += 1
                    continue

                # Mette gli 1x1 in fondo per favorire pezzi più grandi
                random.shuffle(dims)
                l_1x1  = [d for d in dims if d[1] == "1x1"]
                l_altro = [d for d in dims if d[1] != "1x1"]
                dims   = l_altro + l_1x1

                # Prova ogni forma nelle due direzioni
                placed = False
                for shape in dims:
                    for direction in [random.randint(0, 1), None]:
                        if direction is None:
                            break
                        alt_direction = (direction + 1) % 2
                        for d in [direction, alt_direction]:
                            if self._check_brick(matrix, x, y, d, shape[1], (R, G, B)):
                                self._write_brick(matrix, x, y, d, shape[0], shape[1], (R, G, B))
                                placed = True
                                break
                        if placed:
                            break
                    if placed:
                        break

                if not placed:
                    c_null += 1

        return matrix, c_null

    # ------------------------------------------------------------------ #
    #  SALVATAGGIO MATRICE                                                 #
    # ------------------------------------------------------------------ #

    def salva_matrice(self, matrix: np.ndarray,
                      csv_path: str, pkl_path: str):
        """
        Salva la matrice su CSV (leggibile) e pickle (ricaricabile).
        """
        rows, cols = matrix.shape
        os.makedirs(os.path.dirname(csv_path), exist_ok=True)

        with open(csv_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["x", "y", "rgb", "occupied", "coords",
                             "marker", "id", "direction", "brick_dimension"])
            for x in range(rows):
                for y in range(cols):
                    cell = matrix[x, y]
                    if cell is None:
                        continue
                    writer.writerow([
                        x, y,
                        cell["rgb"], cell["occupied"], cell["coords"],
                        cell["marker"], cell["id"],
                        cell["direction"], cell["brick_dimension"],
                    ])

        with open(pkl_path, "wb") as f:
            pickle.dump(matrix, f)

    # ------------------------------------------------------------------ #
    #  STATISTICHE                                                         #
    # ------------------------------------------------------------------ #

    def calcola_statistiche(self, csv_path: str) -> pd.DataFrame:
        """
        Legge il CSV della matrice e restituisce il riepilogo
        dei mattoncini usati per tipologia.
        """
        df = pd.read_csv(csv_path)
        result = (
            df.groupby(["brick_dimension", "id"], as_index=False)["marker"]
            .sum()
        )
        result[["dim_x", "dim_y"]] = (
            result["brick_dimension"].str.split("x", expand=True).astype(int)
        )
        result["area_occupata"] = result["dim_x"] * result["dim_y"] * result["marker"]
        return result[["brick_dimension", "id", "marker", "area_occupata"]]

    # ------------------------------------------------------------------ #
    #  GENERAZIONE IMMAGINE RETICOLO                                       #
    # ------------------------------------------------------------------ #

    def genera_reticolo_matrice(self, n_rows: int, n_cols: int,
                                df: pd.DataFrame) -> Image.Image:
        """
        Genera l'immagine del reticolo dei mattoncini LEGO come PIL.Image.
        Usa matplotlib con backend Agg (nessuna finestra aperta).

        Args:
            n_rows: numero di righe (altezza matrice)
            n_cols: numero di colonne (larghezza matrice)
            df: DataFrame filtrato con i soli marker=1

        Returns:
            PIL.Image del reticolo
        """
        # figsize: almeno 4x4 pollici, scala in base alla dimensione della matrice
        DPI   = 150
        fig_w = max(4.0, n_cols / DPI * 10)
        fig_h = max(4.0, n_rows / DPI * 10)
        fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=DPI)

        for r in df.itertuples():
            row = int(r.x) - 1
            col = int(r.y)
            xl, yl = str(r.brick_dimension).split("x")

            if int(r.direction) == 1:
                h, w = int(yl), int(xl)
            else:
                h, w = int(xl), int(yl)

            # Parsing robusto del colore RGB — gestisce sia "(R, G, B)" che "R,G,B"
            rgb_str = str(r.rgb).strip().strip("()")
            parts   = [p.strip() for p in rgb_str.split(",")]
            try:
                R, G, B = int(parts[0]), int(parts[1]), int(parts[2])
            except (ValueError, IndexError):
                R, G, B = 128, 128, 128   # fallback grigio

            rgb_norm = (R / 255, G / 255, B / 255)
            y_plot   = n_rows - row - h - 1

            ax.add_patch(patches.Rectangle(
                (col, y_plot), w, h,
                linewidth=0.3,
                edgecolor="black",
                facecolor=rgb_norm,
            ))

        # Bordo esterno
        ax.add_patch(patches.Rectangle(
            (0, 0), n_cols, n_rows,
            linewidth=1.0, edgecolor="black", facecolor="none"
        ))

        ax.set_xlim(-1, n_cols + 2)
        ax.set_ylim(-1, n_rows + 2)
        ax.set_aspect("equal")
        ax.axis("off")
        plt.tight_layout(pad=0)

        # Converte la figura matplotlib in PIL.Image senza salvare su disco
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0, dpi=DPI)
        plt.close(fig)
        buf.seek(0)
        return Image.open(buf).copy()

    # ------------------------------------------------------------------ #
    #  RICOSTRUZIONE IMMAGINE DA PICKLE                                    #
    # ------------------------------------------------------------------ #

    def show_image_matrix(self, matrix_path: str) -> Image.Image:
        """
        Ricostruisce l'immagine PIL dalla matrice salvata in pickle.

        Args:
            matrix_path: percorso del file .pkl

        Returns:
            PIL.Image ricostruita dai colori della matrice
        """
        with open(matrix_path, "rb") as f:
            matrix = pickle.load(f)

        altezza   = len(matrix)
        larghezza = len(matrix[0])
        img       = Image.new("RGB", (larghezza, altezza))

        for y in range(altezza):
            for x in range(larghezza):
                cell = matrix[y][x]
                pixel = cell["rgb"] if cell["occupied"] == 1 else (1, 1, 1)
                img.putpixel((x, y), pixel)

        return img
