"""
SERVICE - DatabaseService
==========================
Gestisce la creazione e il caricamento dei dataset CSV:
  - dataset_colours.csv  → colori LEGO disponibili per ogni pezzo
  - dataset_shapes.csv   → forme/dimensioni dei pezzi LEGO

NON conosce la UI. NON contiene logica di business del mosaico.
"""

import os
import re

import pandas as pd

from utils.color_utils import rgb_to_lab


class DatabaseService:

    def __init__(self, db_colours_path: str, db_shapes_path: str):
        self.db_colours_path = db_colours_path
        self.db_shapes_path  = db_shapes_path

    # ------------------------------------------------------------------ #
    #  VERIFICA ESISTENZA                                                  #
    # ------------------------------------------------------------------ #

    def databases_exist(self) -> bool:
        return (
            os.path.isfile(self.db_colours_path) and
            os.path.isfile(self.db_shapes_path)
        )

    # ------------------------------------------------------------------ #
    #  CREAZIONE DATABASE                                                  #
    # ------------------------------------------------------------------ #

    def crea_database(self, root_folder: str):
        """
        Scansiona la cartella Pezzi LEGO e crea i CSV di colori e forme.

        L'applicazione non la chiama: il catalogo è già incluso in data/.
        Serve solo per rigenerarlo quando si aggiungono nuovi pezzi.

        Struttura attesa:
          root_folder/
            NomePezzo DimXDim - CodiceID/
              Palette.png
        """
        righe_colori = []
        righe_forme  = []

        for dirpath, _, _ in os.walk(root_folder):
            name = dirpath.replace(root_folder, "").strip()
            if not name:
                continue

            palette_path = os.path.join(dirpath, "Palette.png")
            if not os.path.isfile(palette_path):
                continue

            piece_id  = name.strip().split()[-1]
            dim_match = re.findall(r"\b\d+x\d+\b", name)
            if not dim_match:
                continue
            dimensione = dim_match[0]
            nome_pezzo = name.replace(piece_id, "").replace("-", "").strip().replace("\\", "")

            palette = self._estrai_palette(palette_path)
            righe_forme.append({"id": piece_id, "nome": nome_pezzo, "area_occupata": dimensione})

            for (r, g, b), value in palette.items():
                L, a, b_lab = rgb_to_lab(r, g, b)
                righe_colori.append({
                    "id": piece_id, "nome": nome_pezzo, "dimensione": dimensione,
                    "R": r, "G": g, "B": b,
                    "alpha": value[0], "luminosita": value[1],
                    "L": L, "a": a, "b": b_lab,
                })

        os.makedirs(os.path.dirname(self.db_colours_path), exist_ok=True)

        df_colours = pd.DataFrame(righe_colori)
        df_colours.to_csv(self.db_colours_path, index=False)

        df_shapes = pd.DataFrame(righe_forme)
        df_shapes.to_csv(self.db_shapes_path, index=False)

    # ------------------------------------------------------------------ #
    #  CARICAMENTO                                                         #
    # ------------------------------------------------------------------ #

    def load_colours(self) -> pd.DataFrame:
        """Carica e restituisce il DataFrame dei colori LEGO."""
        if not os.path.isfile(self.db_colours_path):
            raise FileNotFoundError(f"Database colori non trovato: {self.db_colours_path}")
        return pd.read_csv(self.db_colours_path)

    # ------------------------------------------------------------------ #
    #  PRIVATO                                                             #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _estrai_palette(path: str) -> dict:
        """
        Estrae la palette di colori da un'immagine Palette.png.
        Restituisce un dizionario {(R,G,B): [alpha, luminosita, count]}.
        """
        from PIL import Image as PILImage

        img = PILImage.open(path).convert("RGBA")
        pixels = img.load()
        larghezza, altezza = img.size
        palette = {}

        for y in range(altezza):
            for x in range(larghezza):
                r, g, b, a = pixels[x, y]
                chiave = (r, g, b)
                luminosita = 0.299 * r + 0.587 * g + 0.114 * b
                if chiave in palette:
                    palette[chiave][2] += 1
                else:
                    palette[chiave] = [a, luminosita, 1]

        return {k: v for k, v in palette.items() if 2000 <= v[2] <= 20000}
