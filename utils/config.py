"""
UTILS - Config
===============
Costanti globali dell'applicazione.
"""

import os

APP_NAME    = "Lego Mosaic"
APP_VERSION = "1.0.0"
WINDOW_WIDTH  = 1000
WINDOW_HEIGHT = 700

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.join(BASE_DIR, "..")

# Percorsi dati
DATA_DIR            = os.path.join(ROOT_DIR, "data")
DB_COLOURS_PATH     = os.path.join(DATA_DIR, "dataset_colours.csv")
DB_SHAPES_PATH      = os.path.join(DATA_DIR, "dataset_shapes.csv")
MATRIX_CSV_PATH     = os.path.join(DATA_DIR, "matrice.csv")
MATRIX_PKL_PATH     = os.path.join(DATA_DIR, "matrice.pkl")
PDF_ISTRUZIONI_PATH = os.path.join(DATA_DIR, "istruzioni_mosaico.pdf")
PHOTO_DIR           = os.path.join(ROOT_DIR, "Photo")

# Scala di riduzione default
DEFAULT_SCALE = 0.05

# Tolleranza colore (usata nella mappatura mattoncini)
DEFAULT_TOLERANCE = 52

# Colori UI
# Colori ispirati al sito ufficiale lego.com
# Giallo LEGO: #F6EC35  |  Rosso LEGO: #D11013  |  Nero: #000000
COLORS = {
    "bg_dark":        "#FFFFFF",   # sfondo principale: bianco come lego.com
    "bg_medium":      "#F2F2F2",   # sfondo pannelli: grigio chiarissimo
    "bg_light":       "#E5E5E5",   # sfondo elementi: grigio chiaro
    "accent":         "#D11013",   # rosso LEGO ufficiale
    "accent_hover":   "#FF1A1D",   # rosso leggermente più vivace per hover
    "success":        "#00A850",   # verde LEGO (usato sul sito per conferme)
    "text_primary":   "#000000",   # testo principale: nero puro LEGO
    "text_secondary": "#5A5A5A",   # testo secondario: grigio scuro
    "danger":         "#D11013",   # stesso rosso LEGO per i danger
    "yellow":         "#F6EC35",   # giallo LEGO — usabile per highlight
}

# Font: Cera Pro è il font ufficiale LEGO, non disponibile di sistema.
# Il più vicino disponibile su tutti i sistemi è "Arial Rounded MT Bold"
# per i titoli e "Arial" per il corpo.
FONT_TITLE    = ("Arial Rounded MT Bold", 18, "bold")
FONT_SUBTITLE = ("Arial Rounded MT Bold", 13, "bold")
FONT_BODY     = ("Arial", 11)
FONT_SMALL    = ("Arial", 9)
