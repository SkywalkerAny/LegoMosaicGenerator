"""
MODEL - LegoMosaic
===================
Rappresenta il risultato dell'elaborazione completa:
contiene l'immagine ridotta, l'immagine LEGO prototipo,
la matrice di mattoncini e le statistiche finali.

NON contiene logica di elaborazione — quella sta nei Service.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import numpy as np
from PIL import Image


@dataclass
class MosaicStats:
    """Statistiche sui mattoncini usati nel mosaico."""
    pixel_totali: int
    pixel_allocati: int
    pixel_non_allocati: int
    pezzi_totali: int

    @property
    def pixel_non_allocati_count(self) -> int:
        return self.pixel_totali - self.pixel_allocati

    def __repr__(self):
        return (
            f"MosaicStats(totali={self.pixel_totali}, "
            f"allocati={self.pixel_allocati}, "
            f"pezzi={self.pezzi_totali})"
        )


@dataclass
class LegoMosaic:
    """
    Raccoglie tutti i risultati del processo di creazione del mosaico LEGO.
    """
    # Input
    image_path: str
    scale: float

    # Risultati intermedi
    img_originale: Optional[Image.Image] = None
    img_ridotta: Optional[Image.Image] = None
    img_lego: Optional[Image.Image] = None        # immagine con colori LEGO mappati
    img_reticolo: Optional[Image.Image] = None    # immagine del reticolo mattoncini

    # Matrice numpy dei mattoncini
    matrix: Optional[np.ndarray] = None

    # Statistiche
    stats: Optional[MosaicStats] = None

    # Metadata
    created_at: datetime = field(default_factory=datetime.now)

    @property
    def is_ready(self) -> bool:
        """True se il mosaico è stato completamente elaborato."""
        return self.img_reticolo is not None and self.stats is not None

    def __repr__(self):
        return (
            f"LegoMosaic(path='{self.image_path}', "
            f"scale={self.scale}, ready={self.is_ready})"
        )
