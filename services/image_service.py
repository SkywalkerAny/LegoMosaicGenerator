"""
SERVICE - ImageService
=======================
Gestisce tutte le operazioni sulle immagini:
  - Riduzione dell'immagine originale
  - Estrazione info immagine
  - Mappatura dei colori ai colori LEGO disponibili (crea_immagine_prototipo)

NON conosce la UI. NON conosce la matrice dei mattoncini.
"""

import os

import numpy as np
import pandas as pd
from PIL import Image

from utils.color_utils import rgb_to_lab


class ImageService:

    # ------------------------------------------------------------------ #
    #  RIDUZIONE IMMAGINE                                                  #
    # ------------------------------------------------------------------ #

    def riduci_immagine(self, image_path: str, scale: float,
                        output_path: str = None) -> Image.Image:
        """
        Riduce l'immagine in base a un fattore di scala.

        Args:
            image_path: percorso dell'immagine originale
            scale: fattore di riduzione (es. 0.05 = 5% della dimensione originale)
            output_path: se fornito, salva l'immagine ridotta (usa PNG per lossless)

        Returns:
            Oggetto PIL.Image ridotto
        """
        if not isinstance(image_path, str):
            raise TypeError("image_path deve essere una stringa")
        if not os.path.isfile(image_path):
            raise FileNotFoundError(f"File non trovato: {image_path}")
        if not isinstance(scale, (int, float)):
            raise TypeError("scale deve essere un numero")
        if scale <= 0:
            raise ValueError("scale deve essere > 0")
        if scale > 5:
            raise ValueError("scale troppo grande (max consigliato: 5)")

        img = Image.open(image_path)
        width, height = img.size
        new_width  = int(width * scale)
        new_height = int(height * scale)

        if new_width == 0 or new_height == 0:
            raise ValueError("La dimensione risultante è nulla. Aumenta il valore di scale.")

        resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

        if output_path:
            if resized.mode == "RGBA" and output_path.lower().endswith(".jpg"):
                resized = resized.convert("RGB")
            resized.save(output_path)

        return resized

    # ------------------------------------------------------------------ #
    #  INFO IMMAGINE                                                       #
    # ------------------------------------------------------------------ #

    def estrai_info_immagine(self, image_input) -> dict:
        """
        Estrae le informazioni principali da un'immagine.

        Args:
            image_input: path (str) oppure oggetto PIL.Image

        Returns:
            Dizionario con larghezza, altezza, pixel_totali, ecc.
        """
        if isinstance(image_input, str):
            if not os.path.isfile(image_input):
                raise FileNotFoundError(f"File non trovato: {image_input}")
            img            = Image.open(image_input)
            path           = image_input
            dimensione_file = os.path.getsize(image_input)
            format_        = img.format
        elif isinstance(image_input, Image.Image):
            img            = image_input
            path           = None
            dimensione_file = None
            format_        = img.format
        else:
            raise TypeError("image_input deve essere un path (str) o un PIL.Image")

        width, height = img.size
        return {
            "path":                  path,
            "larghezza":             width,
            "altezza":               height,
            "pixel_totali":          width * height,
            "modalita_colore":       img.mode,
            "formato":               format_,
            "trasparenza":           "A" in img.mode,
            "dimensione_file_bytes": dimensione_file,
        }

    # ------------------------------------------------------------------ #
    #  MAPPATURA COLORI LEGO                                               #
    # ------------------------------------------------------------------ #

    def crea_immagine_prototipo(self, image_input, datasetcolour: pd.DataFrame,
                                mode: str = "RGB") -> tuple:
        """
        Sostituisce ogni pixel dell'immagine con il colore LEGO più vicino.

        Args:
            image_input: path (str) o PIL.Image
            datasetcolour: DataFrame con le colonne R, G, B (e L, a, b se mode=LAB)
            mode: "RGB" per distanza euclidea RGB, "LAB" per distanza percettiva CIELAB

        Returns:
            (img_lego: PIL.Image, info: tuple(n_pixel, larghezza, altezza))
        """
        if isinstance(image_input, str):
            img_input = Image.open(image_input).convert("RGB")
        elif isinstance(image_input, Image.Image):
            img_input = image_input.convert("RGB")
        else:
            raise TypeError("image_input deve essere un path o un PIL.Image")

        pixels_input       = img_input.load()
        larghezza, altezza = img_input.size
        img_output         = Image.new("RGB", (larghezza, altezza))
        pixels_output      = img_output.load()

        for y in range(altezza):
            for x in range(larghezza):
                r, g, b = pixels_input[x, y]

                if mode == "RGB":
                    d = np.sqrt(
                        (datasetcolour["R"] - r) ** 2 +
                        (datasetcolour["G"] - g) ** 2 +
                        (datasetcolour["B"] - b) ** 2
                    )
                else:  # LAB — distanza percettiva
                    L, a_lab, b_lab = rgb_to_lab(r, g, b)
                    d = np.sqrt(
                        (datasetcolour["L"] - L) ** 2 +
                        (datasetcolour["a"] - a_lab) ** 2 +
                        (datasetcolour["b"] - b_lab) ** 2
                    )

                idx            = d.idxmin()
                col_vicino     = tuple(datasetcolour.loc[idx, ["R", "G", "B"]])
                pixels_output[x, y] = col_vicino

        info = (larghezza * altezza, larghezza, altezza)
        return img_output, info
