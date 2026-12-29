"""
CONTROLLER - MosaicController
===============================
Coordina l'intero flusso di elaborazione del mosaico LEGO:

  1. Caricamento del catalogo colori
  2. Riduzione immagine originale
  3. Mappatura colori → colori LEGO (immagine prototipo)
  4. Creazione matrice e posizionamento mattoncini
  5. Salvataggio matrice (CSV + pickle)
  6. Generazione immagine reticolo
  7. Calcolo statistiche

Il Controller:
  - NON disegna nulla
  - NON accede ai file direttamente (delega ai Service)
  - Notifica la View tramite callback (pattern Observer)
  - Riceve i Service tramite Dependency Injection
"""

import os
from typing import Callable, Optional

import pandas as pd
from PIL import Image

from models.lego_mosaic import LegoMosaic, MosaicStats
from services.database_service import DatabaseService
from services.image_service import ImageService
from services.mosaic_service import MosaicService
from services.pdf_istruzioni_service import genera_pdf_istruzioni
from utils.config import (
    MATRIX_CSV_PATH, MATRIX_PKL_PATH,
    PDF_ISTRUZIONI_PATH,
    DEFAULT_SCALE, DEFAULT_TOLERANCE,PHOTO_DIR
)


class MosaicController:

    def __init__(
        self,
        db_service: DatabaseService,
        image_service: ImageService,
        mosaic_service: MosaicService,
    ):
        self.db_svc     = db_service
        self.img_svc    = image_service
        self.mosaic_svc = mosaic_service

        self.mosaic: Optional[LegoMosaic] = None
        self._datasetcolour: Optional[pd.DataFrame] = None

        # Callback che la View registra per ricevere aggiornamenti
        self._on_progress: Optional[Callable[[str, int], None]] = None
        self._on_complete: Optional[Callable[[LegoMosaic], None]] = None
        self._on_error:    Optional[Callable[[str], None]] = None

    # ------------------------------------------------------------------ #
    #  REGISTRAZIONE CALLBACK                                              #
    # ------------------------------------------------------------------ #

    def set_on_progress(self, callback: Callable[[str, int], None]):
        """callback(messaggio, percentuale)"""
        self._on_progress = callback

    def set_on_complete(self, callback: Callable[[LegoMosaic], None]):
        """callback(mosaic) — chiamato quando tutto è pronto"""
        self._on_complete = callback

    def set_on_error(self, callback: Callable[[str], None]):
        """callback(messaggio_errore)"""
        self._on_error = callback

    # ------------------------------------------------------------------ #
    #  INIZIALIZZAZIONE DATABASE                                           #
    # ------------------------------------------------------------------ #

    def inizializza_database(self):
        """
        Carica in memoria il catalogo dei colori incluso in data/.
        Le chiamate successive riusano il DataFrame già caricato (cache).
        """
        try:
            if self._datasetcolour is None:
                self._notify_progress("Caricamento catalogo colori...", 5)
                self._datasetcolour = self.db_svc.load_colours()
        except Exception as e:
            self._notify_error(f"Errore caricamento catalogo colori: {e}")
            raise

    def invalidate_cache(self):
        """
        Forza il ricaricamento del catalogo alla prossima elaborazione.
        Da chiamare se i file CSV vengono modificati esternamente.
        """
        self._datasetcolour = None

    # ------------------------------------------------------------------ #
    #  FLUSSO PRINCIPALE                                                   #
    # ------------------------------------------------------------------ #

    def elabora_immagine(
        self,
        image_path: str,
        scale: float = DEFAULT_SCALE,
        color_mode: str = "RGB",
        tolerance: int = DEFAULT_TOLERANCE,
        output_dir: str = PHOTO_DIR,
    ):
        """
        Esegue l'intero pipeline di elaborazione del mosaico LEGO.

        Args:
            image_path:  percorso immagine originale
            scale:       fattore di riduzione (es. 0.05)
            color_mode:  "RGB" o "LAB"
            tolerance:   tolleranza per la ricerca mattoncini
            output_dir:  cartella dove salvare output (default: Photo/)
        """
        if self._datasetcolour is None:
            self._notify_error("Database non caricato. Chiama prima inizializza_database().")
            return

        try:
            self.mosaic = LegoMosaic(image_path=image_path, scale=scale)

            # 1. Immagine originale
            self._notify_progress("Caricamento immagine originale...", 10)
            self.mosaic.img_originale = Image.open(image_path).convert("RGB")

            # 2. Riduzione
            self._notify_progress("Riduzione immagine...", 20)
            self.mosaic.img_ridotta = self.img_svc.riduci_immagine(image_path, scale)

            # 3. Mappatura colori LEGO
            self._notify_progress("Mappatura colori LEGO...", 35)
            self.mosaic.img_lego, _ = self.img_svc.crea_immagine_prototipo(
                self.mosaic.img_ridotta,
                self._datasetcolour,
                mode=color_mode,
            )

            # Salva l'immagine LEGO prototipo
            if output_dir:
                os.makedirs(output_dir, exist_ok=True)
                base = os.path.splitext(os.path.basename(image_path))[0]
                lego_path = os.path.join(output_dir, f"LEGO_{base}.png")
                self.mosaic.img_lego.save(lego_path, format="PNG")

            # 4. Crea matrice
            self._notify_progress("Creazione matrice mattoncini...", 50)
            matrix = self.mosaic_svc.crea_matrice(self.mosaic.img_lego)

            # 5. Posiziona mattoncini
            self._notify_progress("Posizionamento mattoncini LEGO...", 65)
            matrix, c_null = self.mosaic_svc.posiziona_mattoncini(
                matrix, self._datasetcolour, tolerance
            )
            self.mosaic.matrix = matrix

            # 6. Salva matrice
            self._notify_progress("Salvataggio matrice...", 75)
            self.mosaic_svc.salva_matrice(matrix, MATRIX_CSV_PATH, MATRIX_PKL_PATH)

            # 7. Statistiche
            self._notify_progress("Calcolo statistiche...", 82)
            df_stats  = self.mosaic_svc.calcola_statistiche(MATRIX_CSV_PATH)
            h, w      = matrix.shape
            self.mosaic.stats = MosaicStats(
                pixel_totali       = h * w,
                pixel_allocati     = h * w - c_null,
                pixel_non_allocati = c_null,
                pezzi_totali       = int(df_stats["marker"].sum()),
            )

            # 8. Genera reticolo
            self._notify_progress("Generazione reticolo...", 90)
            df_filtrato = pd.read_csv(MATRIX_CSV_PATH)
            df_filtrato = df_filtrato[df_filtrato["marker"] == 1]
            self.mosaic.img_reticolo = self.mosaic_svc.genera_reticolo_matrice(h, w, df_filtrato)

            # Salva reticolo
            if output_dir:
                reticolo_path = os.path.join(output_dir, f"RETICOLO_{base}.png")
                self.mosaic.img_reticolo.save(reticolo_path, format="PNG")

            self._notify_progress("Completato!", 100)
            self._notify_complete(self.mosaic)

        except Exception as e:
            self._notify_error(str(e))
            raise

    # ------------------------------------------------------------------ #
    #  QUERY                                                               #
    # ------------------------------------------------------------------ #

    def get_stats_dataframe(self) -> Optional[pd.DataFrame]:
        """Restituisce il DataFrame delle statistiche mattoncini."""
        if not os.path.isfile(MATRIX_CSV_PATH):
            return None
        return self.mosaic_svc.calcola_statistiche(MATRIX_CSV_PATH)

    def get_info_immagine(self, image_path: str) -> dict:
        return self.img_svc.estrai_info_immagine(image_path)

    def genera_pdf(self, righe_per_pagina: int = 1) -> str:
        """
        Genera il PDF delle istruzioni di montaggio dalla matrice CSV
        e lo salva nella cartella data/.

        Args:
            righe_per_pagina: quante righe dell'immagine per pagina PDF.

        Returns:
            Percorso del PDF generato.

        Raises:
            FileNotFoundError: se matrice.csv non esiste ancora.
            Exception: propagata dal service in caso di errore.
        """
        if not os.path.isfile(MATRIX_CSV_PATH):
            raise FileNotFoundError(
                "matrice.csv non trovata. Genera prima il mosaico."
            )
        genera_pdf_istruzioni(
            csv_path=MATRIX_CSV_PATH,
            output_pdf_path=PDF_ISTRUZIONI_PATH,
            righe_per_pagina=righe_per_pagina,
        )
        return PDF_ISTRUZIONI_PATH

    # ------------------------------------------------------------------ #
    #  PRIVATO                                                             #
    # ------------------------------------------------------------------ #

    def _notify_progress(self, msg: str, pct: int):
        if self._on_progress:
            self._on_progress(msg, pct)

    def _notify_complete(self, mosaic: LegoMosaic):
        if self._on_complete:
            self._on_complete(mosaic)

    def _notify_error(self, msg: str):
        if self._on_error:
            self._on_error(msg)
