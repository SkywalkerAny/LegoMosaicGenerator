# utils/logger.py

# ┌─────────────┬────────────────────────────────────────────────────────────────────┐
# │ Livello     │ Quando usarlo                                                      │
# ├─────────────┼────────────────────────────────────────────────────────────────────┤
# │ DEBUG       │ Dettagli tecnici utili solo durante lo sviluppo                    │
# │             │ (valori variabili, step interni)                                   │
# ├─────────────┼────────────────────────────────────────────────────────────────────┤
# │ INFO        │ Operazioni normali completate con successo                         │
# │             │ ("Database caricato", "PDF generato")                              │
# ├─────────────┼────────────────────────────────────────────────────────────────────┤
# │ WARNING     │ Qualcosa di inatteso ma non bloccante                              │
# │             │ ("Pixel non allocati: 12")                                         │
# ├─────────────┼────────────────────────────────────────────────────────────────────┤
# │ ERROR       │ Errore gestito che compromette un'operazione                       │
# │             │ ("File non trovato")                                               │
# ├─────────────┼────────────────────────────────────────────────────────────────────┤
# │ CRITICAL    │ Errore grave che blocca l'applicazione (raro)                      │
# └─────────────┴────────────────────────────────────────────────────────────────────┘

import logging
import os

def setup_logging(data_dir: str, level=logging.DEBUG):
    log_path = os.path.join(data_dir, "app.log")
    
    logging.basicConfig(
        level=level,
        format="%(asctime)s  %(levelname)-8s  %(name)s  —  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(),
        ]
    )
    logging.getLogger("PIL").setLevel(logging.WARNING)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)