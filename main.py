"""
MAIN - Entry point
===================
Assembla i componenti e avvia l'applicazione.

Dependency Injection:
  DatabaseService          → MosaicController
  ImageService             → MosaicController
  MosaicService            → MosaicController
  MosaicController         → MainWindow
"""

import os
import sys
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.logger import setup_logging
from utils.config import DATA_DIR

from services.database_service import DatabaseService
from services.image_service import ImageService
from services.mosaic_service import MosaicService
from controllers.mosaic_controller import MosaicController
from views.main_window import MainWindow
from utils.config import DB_COLOURS_PATH, DB_SHAPES_PATH, DATA_DIR


def main():
    # Crea le cartelle necessarie
    os.makedirs(DATA_DIR, exist_ok=True)
    
    # Settaggio del modulo del logging
    setup_logging(DATA_DIR)

    # Crea i Service
    db_service     = DatabaseService(DB_COLOURS_PATH, DB_SHAPES_PATH)
    image_service  = ImageService()
    mosaic_service = MosaicService()

    # Crea il Controller iniettando i Service
    controller = MosaicController(
        db_service=db_service,
        image_service=image_service,
        mosaic_service=mosaic_service,
    )

    # Crea la View iniettando il Controller
    root = tk.Tk()
    MainWindow(root=root, controller=controller)

    # Avvia il loop UI
    root.mainloop()


if __name__ == "__main__":
    main()
