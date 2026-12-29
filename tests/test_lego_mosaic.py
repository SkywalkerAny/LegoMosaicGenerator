"""
TESTS - Lego Mosaic
====================
Test unitari per Model, Utils e Service (senza UI).
Esegui con: python -m unittest discover tests
"""

import os
import sys
import tempfile
import unittest
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from utils.color_utils import rgb_to_lab
from models.lego_color import LegoColor
from models.lego_mosaic import LegoMosaic, MosaicStats
from services.image_service import ImageService
from services.mosaic_service import MosaicService


# ------------------------------------------------------------------ #
#  TEST UTILS                                                          #
# ------------------------------------------------------------------ #

class TestColorUtils(unittest.TestCase):

    def test_rgb_to_lab_black(self):
        L, a, b = rgb_to_lab(0, 0, 0)
        self.assertAlmostEqual(L, 0.0, places=1)

    def test_rgb_to_lab_white(self):
        L, a, b = rgb_to_lab(255, 255, 255)
        self.assertAlmostEqual(L, 100.0, places=0)

    def test_rgb_to_lab_returns_tuple(self):
        result = rgb_to_lab(128, 64, 32)
        self.assertEqual(len(result), 3)


# ------------------------------------------------------------------ #
#  TEST MODEL                                                          #
# ------------------------------------------------------------------ #

class TestLegoMosaic(unittest.TestCase):

    def test_is_ready_false_when_empty(self):
        mosaic = LegoMosaic(image_path="test.jpg", scale=0.05)
        self.assertFalse(mosaic.is_ready)

    def test_is_ready_true_when_complete(self):
        mosaic = LegoMosaic(image_path="test.jpg", scale=0.05)
        mosaic.img_reticolo = Image.new("RGB", (10, 10))
        mosaic.stats = MosaicStats(100, 90, 10, 25)
        self.assertTrue(mosaic.is_ready)

    def test_stats_pixel_non_allocati(self):
        stats = MosaicStats(pixel_totali=100, pixel_allocati=80,
                            pixel_non_allocati=20, pezzi_totali=30)
        self.assertEqual(stats.pixel_non_allocati, 20)


class TestLegoColor(unittest.TestCase):

    def _make_color(self):
        return LegoColor(id="3024", nome="Plate 1x1", dimensione="1x1",
                         R=255, G=0, B=0,
                         alpha=255, luminosita=76.2,
                         L=53.2, a=80.1, b=67.2)

    def test_rgb_property(self):
        c = self._make_color()
        self.assertEqual(c.rgb, (255, 0, 0))

    def test_lab_property(self):
        c = self._make_color()
        self.assertEqual(len(c.lab), 3)


# ------------------------------------------------------------------ #
#  TEST IMAGE SERVICE                                                  #
# ------------------------------------------------------------------ #

class TestImageService(unittest.TestCase):

    def setUp(self):
        self.svc  = ImageService()
        self.tmpd = tempfile.mkdtemp()

        # Crea un'immagine PNG di test
        self.img_path = os.path.join(self.tmpd, "test.png")
        img = Image.new("RGB", (100, 80), color=(200, 100, 50))
        img.save(self.img_path)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpd, ignore_errors=True)

    def test_riduci_immagine(self):
        ridotta = self.svc.riduci_immagine(self.img_path, scale=0.5)
        self.assertEqual(ridotta.size, (50, 40))

    def test_riduci_immagine_scale_zero_raises(self):
        with self.assertRaises(ValueError):
            self.svc.riduci_immagine(self.img_path, scale=0)

    def test_riduci_immagine_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            self.svc.riduci_immagine("/inesistente/path.png", scale=0.5)

    def test_estrai_info_immagine_from_path(self):
        info = self.svc.estrai_info_immagine(self.img_path)
        self.assertEqual(info["larghezza"], 100)
        self.assertEqual(info["altezza"], 80)
        self.assertEqual(info["pixel_totali"], 8000)

    def test_estrai_info_immagine_from_pil(self):
        img  = Image.new("RGB", (60, 40))
        info = self.svc.estrai_info_immagine(img)
        self.assertEqual(info["larghezza"], 60)
        self.assertIsNone(info["path"])

    def test_crea_immagine_prototipo(self):
        import pandas as pd
        img = Image.new("RGB", (4, 4), color=(255, 0, 0))
        df  = pd.DataFrame([
            {"R": 255, "G": 0,   "B": 0,   "L": 53.0, "a": 80.0, "b": 67.0},
            {"R": 0,   "G": 255, "B": 0,   "L": 87.0, "a": -86.0, "b": 83.0},
            {"R": 0,   "G": 0,   "B": 255, "L": 32.0, "a": 79.0, "b": -107.0},
        ])
        img_out, info = self.svc.crea_immagine_prototipo(img, df, mode="RGB")
        self.assertEqual(img_out.size, img.size)
        self.assertEqual(info[0], 16)  # 4x4 pixel


# ------------------------------------------------------------------ #
#  TEST MOSAIC SERVICE                                                 #
# ------------------------------------------------------------------ #

class TestMosaicService(unittest.TestCase):

    def setUp(self):
        self.svc  = MosaicService()
        self.tmpd = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpd, ignore_errors=True)

    def test_crea_matrice_shape(self):
        img    = Image.new("RGB", (10, 8), color=(100, 150, 200))
        matrix = self.svc.crea_matrice(img)
        self.assertEqual(matrix.shape, (8, 10))  # (height, width)

    def test_crea_matrice_cell_structure(self):
        img    = Image.new("RGB", (5, 5), color=(50, 100, 150))
        matrix = self.svc.crea_matrice(img)
        cell   = matrix[0, 0]
        self.assertIn("rgb",             cell)
        self.assertIn("occupied",        cell)
        self.assertIn("brick_dimension", cell)
        self.assertEqual(cell["occupied"], 0)
        self.assertEqual(cell["rgb"],      (50, 100, 150))

    def test_salva_e_ricarica_matrice(self):
        img    = Image.new("RGB", (4, 4), color=(80, 80, 80))
        matrix = self.svc.crea_matrice(img)
        csv_p  = os.path.join(self.tmpd, "matrice.csv")
        pkl_p  = os.path.join(self.tmpd, "matrice.pkl")
        self.svc.salva_matrice(matrix, csv_p, pkl_p)
        self.assertTrue(os.path.isfile(csv_p))
        self.assertTrue(os.path.isfile(pkl_p))

    def test_show_image_matrix(self):
        img    = Image.new("RGB", (6, 6), color=(200, 100, 50))
        matrix = self.svc.crea_matrice(img)
        # Marca tutte le celle come occupate per poter ricostruire l'immagine
        for y in range(6):
            for x in range(6):
                matrix[y, x]["occupied"] = 1
        pkl_p = os.path.join(self.tmpd, "m.pkl")
        import pickle
        with open(pkl_p, "wb") as f:
            pickle.dump(matrix, f)
        img_out = self.svc.show_image_matrix(pkl_p)
        self.assertEqual(img_out.size, (6, 6))


# ------------------------------------------------------------------ #
#  TEST PIPELINE (dal colore al PDF)                                   #
# ------------------------------------------------------------------ #

class TestPipeline(unittest.TestCase):

    def setUp(self):
        self.svc  = MosaicService()
        self.tmpd = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpd, ignore_errors=True)

    def _catalogo(self):
        import pandas as pd
        return pd.DataFrame([
            {"id": "3005", "dimensione": "1x1", "R": 255, "G": 0, "B": 0},
            {"id": "3003", "dimensione": "2x2", "R": 255, "G": 0, "B": 0},
        ])

    def test_mattoncini_coprono_tutta_l_immagine(self):
        matrix = self.svc.crea_matrice(Image.new("RGB", (4, 4), (255, 0, 0)))
        matrix, non_allocati = self.svc.posiziona_mattoncini(matrix, self._catalogo())
        self.assertEqual(non_allocati, 0)
        self.assertTrue(all(c["occupied"] == 1 for c in matrix.flat))

    def test_preferisce_i_pezzi_grandi(self):
        matrix = self.svc.crea_matrice(Image.new("RGB", (4, 4), (255, 0, 0)))
        matrix, _ = self.svc.posiziona_mattoncini(matrix, self._catalogo())
        # Un quadrato 4x4 si copre con quattro mattoncini 2x2
        self.assertEqual(sum(c["marker"] for c in matrix.flat), 4)

    def test_colore_assente_non_viene_allocato(self):
        matrix = self.svc.crea_matrice(Image.new("RGB", (2, 2), (0, 0, 255)))
        _, non_allocati = self.svc.posiziona_mattoncini(matrix, self._catalogo())
        self.assertEqual(non_allocati, 4)

    def test_pdf_istruzioni_viene_generato(self):
        from services.pdf_istruzioni_service import genera_pdf_istruzioni
        matrix = self.svc.crea_matrice(Image.new("RGB", (4, 4), (255, 0, 0)))
        matrix, _ = self.svc.posiziona_mattoncini(matrix, self._catalogo())
        csv_p = os.path.join(self.tmpd, "matrice.csv")
        pdf_p = os.path.join(self.tmpd, "istruzioni.pdf")
        self.svc.salva_matrice(matrix, csv_p, os.path.join(self.tmpd, "m.pkl"))
        self.assertGreater(genera_pdf_istruzioni(csv_p, pdf_p), 0)
        with open(pdf_p, "rb") as f:
            self.assertEqual(f.read(4), b"%PDF")


if __name__ == "__main__":
    unittest.main(verbosity=2)
