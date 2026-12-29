"""
SERVICE - PdfIstruzioniService
===============================
Genera un PDF con le istruzioni di montaggio del mosaico LEGO
a partire dal file matrice.csv.

Logica di disegno per ogni pezzo:
  - brick_dimension = "AxB"  →  A = numero righe, B = numero colonne  (direction=0)
  - direction = 1             →  il pezzo è verticale: dimensioni invertite (B righe, A colonne)
  - I pezzi di una stessa riga si attaccano senza spazio
  - Più righe dell'immagine per pagina → impilate verticalmente senza spazio,
    esattamente come appaiono nel reticolo

Dipendenze: pip install reportlab pandas
"""

import ast
from collections import defaultdict

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas


# ── Costanti layout ────────────────────────────────────────────────────────────

PAGE_W, PAGE_H = landscape(A4)
MARGIN_X       = 12 * mm
MARGIN_TOP     = 14 * mm    # spazio per intestazione
MARGIN_BOT     = 36 * mm    # spazio per lista pezzi
DRAW_W         = PAGE_W - 2 * MARGIN_X   # larghezza utile per disegnare
DRAW_H         = PAGE_H - MARGIN_TOP - MARGIN_BOT  # altezza utile per le righe

LEGO_RED       = colors.HexColor("#D11013")
TEXT_DARK      = colors.HexColor("#1A1A1A")
BG_COLOR       = colors.HexColor("#F5F5F5")


# ── Helpers ────────────────────────────────────────────────────────────────────

def _parse_rgb(rgb_str: str) -> tuple:
    try:
        cleaned = str(rgb_str).strip().strip("()")
        parts   = [int(p.strip()) for p in cleaned.split(",")]
        return tuple(parts[:3])
    except Exception as e:
        print("ERRORE RGB:", rgb_str)  # 👈 QUESTO
        return (255, 0, 0)  # rosso acceso per debug


def _rl_color(rgb: tuple) -> colors.Color:
    r, g, b = rgb
    return colors.Color(r / 255, g / 255, b / 255)


def _text_color_for_bg(rgb: tuple) -> colors.Color:
    """Bianco o nero a seconda della luminosità dello sfondo."""
    r, g, b = rgb
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return colors.white if lum < 140 else TEXT_DARK


def _effective_dims(brick_dimension: str, direction: int) -> tuple:
    """
    Restituisce (n_cols_studs, n_rows_studs) — cioè:
      - quante colonne occupa il pezzo (larghezza in stud)
      - quante righe occupa il pezzo  (altezza in stud)

    brick_dimension = "AxB":
      direction=0 → A=righe, B=colonne  → width=B, height=A
      direction=1 → ruotato 90°         → width=A, height=B
    """
    a, b = map(int, brick_dimension.split("x"))
    if direction == 0:
        return b, a   # (width_studs, height_studs)
    else:
        return a, b   # invertito


# ── Funzione principale ────────────────────────────────────────────────────────

def genera_pdf_istruzioni(
    csv_path: str,
    output_pdf_path: str,
    righe_per_pagina: int = 1,
) -> int:
    """
    Genera il PDF delle istruzioni di montaggio dal file matrice.csv.

    Args:
        csv_path:          percorso del file matrice.csv
        output_pdf_path:   percorso del PDF di output
        righe_per_pagina:  quante righe dell'immagine disegnare per pagina.
                           Le righe sono impilate verticalmente senza spazio,
                           come nel reticolo.

    Returns:
        Numero di pagine generate.
    """
    # ── 1. Caricamento e filtraggio ───────────────────────────────────────
    df = pd.read_csv(csv_path)

    # Solo le celle radice dei mattoncini (marker=1)
    df_m = df[df["marker"] == 1].copy()
    df_m["rgb_tuple"] = df_m["rgb"].apply(_parse_rgb)
    df_m["dir_int"]   = df_m["direction"].fillna(0).astype(int)
    df_m["row_idx"]   = df_m["x"].astype(int)
    df_m["col_idx"]   = df_m["y"].astype(int)


    image_rows = sorted(df_m["row_idx"].unique())
    n_image_rows = len(image_rows)

    # Larghezza totale del mosaico in stud (numero colonne)
    n_cols_total = int(df["y"].max()) + 1

    # ── 2. Calcolo dimensione stud ────────────────────────────────────────
    # L'altezza massima di un pezzo (in stud) tra tutte le righe da disegnare
    # la usiamo per calcolare stud_h; stud_w è determinato dalla larghezza pagina.
    #
    # stud_w: larghezza di 1 stud in punti = DRAW_W / n_cols_total
    # stud_h: altezza  di 1 stud in punti = DRAW_H / (righe_per_pagina * max_height_studs)
    #
    # Usiamo lo stesso valore per entrambi (stud è quadrato) → prendiamo il minore.

    # Altezza massima in stud di un pezzo in qualsiasi riga
    max_h_studs = 1
    for _, brick in df_m.iterrows():
        _, h = _effective_dims(brick["brick_dimension"], int(brick["dir_int"]))
        if h > max_h_studs:
            max_h_studs = h

    stud_from_w = DRAW_W / n_cols_total
    stud_from_h = DRAW_H / (righe_per_pagina * max_h_studs)
    stud_pt     = min(stud_from_w, stud_from_h)  # stud è quadrato

    # Altezza effettiva di una riga (in punti) = max altezza stud × stud_pt
    row_h_pt = max_h_studs * stud_pt

    # ── 3. Suddivisione in pagine ─────────────────────────────────────────
    pages = [
        image_rows[i : i + righe_per_pagina]
        for i in range(0, n_image_rows, righe_per_pagina)
    ]
    n_pages = len(pages)

    # ── 4. Generazione PDF ────────────────────────────────────────────────
    c = rl_canvas.Canvas(output_pdf_path, pagesize=landscape(A4))
    c.setTitle("Istruzioni Montaggio Mosaico LEGO")
    c.setAuthor("Lego Mosaic Generator")

    for page_num, page_rows in enumerate(pages, start=1):

        # Raccoglie tutti i pezzi di questa pagina per la lista in fondo
        page_bricks = df_m[df_m["row_idx"].isin(page_rows)]


        # ── Intestazione ─────────────────────────────────────────────────
        first_row = page_rows[0] + 1
        last_row  = page_rows[-1] + 1
        row_label = (f"Riga {first_row}" if first_row == last_row
                     else f"Righe {first_row}–{last_row}")
        _draw_header(c, row_label, n_image_rows, page_num, n_pages)

        # ── Righe dell'immagine impilate verticalmente ────────────────────
        # La prima riga parte dall'alto dell'area di disegno,
        # le successive si attaccano subito sotto senza spazio.
        y_top = PAGE_H - MARGIN_TOP  # bordo superiore area disegno

        for idx_in_page, row_idx in enumerate(page_rows):
            row_bricks = (
                df_m[df_m["row_idx"] == row_idx]
                .sort_values("col_idx")
            )

            # Passa il bordo superiore della riga corrente
            _draw_image_row(c, row_bricks, y_top, stud_pt, row_h_pt)

            # La prossima riga parte esattamente dove finisce questa (no spazio)
            y_top -= row_h_pt

        # ── Lista pezzi in fondo ──────────────────────────────────────────
        _draw_parts_list(c, page_bricks)

        # ── Numero pagina ─────────────────────────────────────────────────
        _draw_page_number(c, page_num, n_pages)

        c.showPage()

    c.save()
    return n_pages


# ── Funzioni di disegno ────────────────────────────────────────────────────────

def _draw_image_row(c: rl_canvas.Canvas, row_bricks,
                    y_top: float, stud_pt: float, row_h_pt: float):
    """
    Disegna tutti i mattoncini di una riga dell'immagine.

    Coordinate:
      - y_top: bordo SUPERIORE della riga in punti PDF
      - Ogni pezzo parte dall'angolo top-left: bx = MARGIN_X + col_idx * stud_pt
        by (PDF, dal basso) = y_top - bh   (perché ReportLab ha y=0 in basso)
      - I pezzi si attaccano orizzontalmente senza spazio

    Args:
        y_top:     coordinata y del bordo superiore della riga (in punti PDF)
        stud_pt:   dimensione di 1 stud in punti
        row_h_pt:  altezza totale della riga in punti (= max_h_studs * stud_pt)
    """
    for brick in row_bricks.itertuples():

        # Step 2: leggi direzione e dimensione
        w_studs, h_studs = _effective_dims(brick.brick_dimension, brick.dir_int)

        # Step 3: coordinate angolo top-left del mattoncino
        bx = MARGIN_X + brick.col_idx * stud_pt
        bw = w_studs * stud_pt
        bh = h_studs * stud_pt

        # ReportLab: y cresce verso l'alto → top-left = y_top - bh
        by = y_top - bh

        # Step 4: disegna e colora
        _draw_brick(c, bx, by, bw, bh,
                    brick.rgb_tuple, str(brick.id),
                    brick.brick_dimension, brick.dir_int)


def _draw_brick(c: rl_canvas.Canvas,
                bx: float, by: float, bw: float, bh: float,
                rgb: tuple, piece_id: str,
                brick_dim: str, direction: int):
    """
    Disegna un singolo mattoncino LEGO:
      - rettangolo pieno del colore del pezzo
      - bordo scuro
      - ID pezzo scalato per entrare nel rettangolo
      - dimensione effettiva sotto l'ID
    """
    fill  = _rl_color(rgb)
    txt_c = _text_color_for_bg(rgb)

    c.saveState()

    # ── Rettangolo colorato ───────────────────────────────────────────────
    c.setFillColor(fill)
    c.setStrokeColor(colors.HexColor("#444444"))
    c.setLineWidth(0.5)
    c.rect(bx, by, bw, bh, fill=1, stroke=1)

    # Dimensione effettiva da mostrare (dopo applicazione direction)
    w_s, h_s  = _effective_dims(brick_dim, direction)
    dim_label = f"{w_s}x{h_s}"

    cx    = bx + bw / 2
    mid_y = by + bh / 2

    font_id  = _fit_font_size(c, piece_id,  bw * 0.88, bh * 0.52, "Helvetica-Bold", 3.5, 12)
    font_dim = _fit_font_size(c, dim_label, bw * 0.88, bh * 0.35, "Helvetica",       3.0,  9)

    # Imposta colore testo DOPO il rettangolo, con stato pulito
    c.setFillColor(txt_c)
    c.setFont("Helvetica-Bold", font_id)
    c.drawCentredString(cx, mid_y + font_id * 0.15, piece_id)

    c.setFont("Helvetica", font_dim)
    c.drawCentredString(cx, mid_y - font_dim * 1.1, dim_label)

    c.restoreState()


def _fit_font_size(c, text: str, max_w: float, max_h: float,
                   font_name: str, min_size: float, max_size: float) -> float:
    """
    Trova la dimensione massima del font tale che `text` entri in max_w × max_h.
    Usa una ricerca lineare decrescente (veloce per intervalli piccoli).
    """
    size = max_size
    while size >= min_size:
        c.setFont(font_name, size)
        tw = c.stringWidth(text, font_name, size)
        if tw <= max_w and size <= max_h:
            return size
        size -= 0.5
    return min_size


def _draw_header(c: rl_canvas.Canvas, row_label: str, n_image_rows: int,
                 page_num: int, total_pages: int):
    """Intestazione rossa LEGO con etichetta riga."""
    h = MARGIN_TOP
    c.setFillColor(LEGO_RED)
    c.rect(0, PAGE_H - h, PAGE_W, h, fill=1, stroke=0)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(MARGIN_X, PAGE_H - h + 4 * mm,
                 f"LEGO MOSAIC  —  {row_label}  (mosaico: {n_image_rows} righe totali)")

    c.setFont("Helvetica", 9)
    c.drawRightString(PAGE_W - MARGIN_X, PAGE_H - h + 4 * mm,
                      "🧱 Lego Mosaic Generator")


def _draw_parts_list(c: rl_canvas.Canvas, page_bricks):
    """
    Lista pezzi necessari per le righe di questa pagina,
    nell'area inferiore della pagina.
    """
    # Separatore rosso
    sep_y = MARGIN_BOT - 2 * mm
    c.setStrokeColor(LEGO_RED)
    c.setLineWidth(1.0)
    c.line(MARGIN_X, sep_y, PAGE_W - MARGIN_X, sep_y)

    # Titolo
    c.setFillColor(LEGO_RED)
    c.setFont("Helvetica-Bold", 7.5)
    c.drawString(MARGIN_X, sep_y - 5 * mm, "PEZZI NECESSARI")

    # Raggruppa per (id, brick_dimension, rgb)
    counts  = defaultdict(int)
    rgb_map = {}
    for b in page_bricks.itertuples():
        key = (str(b.id), b.brick_dimension)
        counts[key]  += 1
        rgb_map[key]  = b.rgb_tuple

    items = sorted(counts.items(), key=lambda x: -x[1])

    SWATCH  = 5.5 * mm
    COL_W   = 40 * mm
    N_COLS  = max(1, int((PAGE_W - 2 * MARGIN_X) / COL_W))
    x0      = MARGIN_X
    y0      = sep_y - 14 * mm    # aumentato da 10 a 14 mm

    for i, ((pid, dim), qty) in enumerate(items):
        ci = i % N_COLS
        ri = i // N_COLS
        x  = x0 + ci * COL_W
        y  = y0 - ri * (SWATCH + 2.5 * mm)   # aumentato gap tra righe
        if y < 2 * mm:
            break

        rgb = rgb_map[(pid, dim)]

        c.saveState()

        # Quadratino colore
        c.setFillColor(_rl_color(rgb))
        c.setStrokeColor(colors.HexColor("#555555"))
        c.setLineWidth(0.4)
        c.rect(x, y, SWATCH, SWATCH, fill=1, stroke=1)

        # Testo
        c.setFillColor(TEXT_DARK)
        c.setFont("Helvetica-Bold", 7)
        c.drawString(x + SWATCH + 1.5 * mm, y + SWATCH / 2 + 0.8 * mm,
                     f"{qty}×  {pid}")
        c.setFont("Helvetica", 6.5)
        c.drawString(x + SWATCH + 1.5 * mm, y + SWATCH / 2 - 3 * mm,
                     f"({dim})")

        c.restoreState()


def _draw_page_number(c: rl_canvas.Canvas, page_num: int, total: int):
    c.setFillColor(colors.HexColor("#999999"))
    c.setFont("Helvetica", 7)
    c.drawCentredString(PAGE_W / 2, 4 * mm,
                        f"Pagina {page_num} di {total}")


# ── Entry point standalone ─────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    csv_in          = sys.argv[1] if len(sys.argv) > 1 else "data/matrice.csv"
    pdf_out         = sys.argv[2] if len(sys.argv) > 2 else "data/istruzioni_mosaico.pdf"
    righe_per_pag   = int(sys.argv[3]) if len(sys.argv) > 3 else 1

    print(f"CSV:              {csv_in}")
    print(f"Output PDF:       {pdf_out}")
    print(f"Righe per pagina: {righe_per_pag}")

    n = genera_pdf_istruzioni(csv_in, pdf_out, righe_per_pagina=righe_per_pag)
    print(f"PDF generato: {n} pagine")