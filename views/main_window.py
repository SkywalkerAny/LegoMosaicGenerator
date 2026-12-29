"""
VIEW - MainWindow
==================
Finestra principale dell'applicazione Lego Mosaic.

Nuove funzionalità rispetto alla v1:
  - Zoom e pan su tutti e tre i canvas (rotella mouse + drag)
  - Anteprima dimensioni in tempo reale al variare della scala
  - Salvataggio e caricamento progetto (pickle .lmosaic)
"""

import pickle
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import logging
logger = logging.getLogger(__name__)

from PIL import Image, ImageTk

from utils.config import (
    APP_NAME, APP_VERSION, WINDOW_WIDTH, WINDOW_HEIGHT,
    COLORS, FONT_TITLE, FONT_SUBTITLE, FONT_BODY, FONT_SMALL,
    DEFAULT_SCALE,
)



# ── ZoomCanvas ────────────────────────────────────────────────────────────────

class ZoomCanvas(tk.Canvas):
    """
    Canvas con zoom (rotella mouse) e pan (drag tasto sinistro).

    Funzionamento:
      - Memorizza l'immagine PIL in _pil_img
      - Mantiene zoom (_zoom) e offset (_offset_x, _offset_y)
      - Ad ogni evento ridisegna l'immagine scalata e traslata
      - Doppio click → reset alla vista fit-to-canvas
    """

    ZOOM_STEP = 1.15
    ZOOM_MIN  = 0.05
    ZOOM_MAX  = 20.0

    def __init__(self, parent, **kwargs):
        super().__init__(parent, highlightthickness=0, **kwargs)

        self._pil_img    = None
        self._tk_img     = None
        self._zoom       = 1.0
        self._offset_x   = 0.0
        self._offset_y   = 0.0
        self._drag_start = None
        self._first_render_done = False   # True dopo il primo fit riuscito

        self.bind("<Configure>",       self._on_configure)
        self.bind("<MouseWheel>",       self._on_mousewheel)   # Windows / macOS
        self.bind("<Button-4>",         self._on_scroll_up)    # Linux su
        self.bind("<Button-5>",         self._on_scroll_down)  # Linux giu
        self.bind("<ButtonPress-1>",    self._on_drag_start)
        self.bind("<B1-Motion>",        self._on_drag_motion)
        self.bind("<ButtonRelease-1>",  self._on_drag_end)
        self.bind("<Double-Button-1>",  self._on_reset_zoom)

    # ------------------------------------------------------------------ #
    #  API PUBBLICA                                                        #
    # ------------------------------------------------------------------ #

    def set_image(self, img: Image.Image, reset_view: bool = True):
        """Carica una nuova immagine. reset_view=True → fit-to-canvas."""
        self._pil_img = img
        self._first_render_done = False   # nuova immagine → nuovo fit
        if reset_view:
            # Se il canvas non è ancora visibile (tab non attivo),
            # winfo_width() restituisce 1: ritardiamo il rendering.
            self.update_idletasks()
            if self.winfo_width() <= 1:
                self.after(50, self._fit_to_canvas)
            else:
                self._fit_to_canvas()
        else:
            self._redraw()

    def clear(self, placeholder: str = ""):
        """Rimuove l'immagine e mostra un placeholder."""
        self._pil_img = None
        self._tk_img  = None
        self._first_render_done = False
        self.delete("all")
        if placeholder:
            self.after(50, lambda: self._draw_placeholder(placeholder))

    # ------------------------------------------------------------------ #
    #  ZOOM                                                                #
    # ------------------------------------------------------------------ #

    def _on_mousewheel(self, event):
        factor = self.ZOOM_STEP if event.delta > 0 else 1 / self.ZOOM_STEP
        self._apply_zoom(factor, event.x, event.y)

    def _on_scroll_up(self, event):
        self._apply_zoom(self.ZOOM_STEP, event.x, event.y)

    def _on_scroll_down(self, event):
        self._apply_zoom(1 / self.ZOOM_STEP, event.x, event.y)

    def _apply_zoom(self, factor: float, cx: float, cy: float):
        """
        Zoom centrato sul punto (cx, cy): il pixel sotto il cursore
        rimane fisso dopo lo zoom.
        """
        if self._pil_img is None:
            return
        new_zoom = max(self.ZOOM_MIN, min(self.ZOOM_MAX, self._zoom * factor))
        if new_zoom == self._zoom:
            return
        self._offset_x = cx - (cx - self._offset_x) * (new_zoom / self._zoom)
        self._offset_y = cy - (cy - self._offset_y) * (new_zoom / self._zoom)
        self._zoom = new_zoom
        self._redraw()

    # ------------------------------------------------------------------ #
    #  PAN                                                                 #
    # ------------------------------------------------------------------ #

    def _on_drag_start(self, event):
        self._drag_start = (event.x, event.y)
        self.config(cursor="fleur")

    def _on_drag_motion(self, event):
        if self._drag_start is None or self._pil_img is None:
            return
        dx = event.x - self._drag_start[0]
        dy = event.y - self._drag_start[1]
        self._offset_x  += dx
        self._offset_y  += dy
        self._drag_start = (event.x, event.y)
        self._redraw()

    def _on_drag_end(self, event):
        self._drag_start = None
        self.config(cursor="")

    def _on_reset_zoom(self, event):
        self._fit_to_canvas()

    # ------------------------------------------------------------------ #
    #  RENDERING                                                           #
    # ------------------------------------------------------------------ #

    def _on_configure(self, event):
        if self._pil_img is None:
            return
        if not self._first_render_done:
            # Prima volta che il canvas diventa visibile: fit-to-canvas
            self.after(10, self._fit_to_canvas)
        else:
            # Finestra ridimensionata con zoom attivo: mantieni zoom e ridisegna
            self._redraw()

    def _fit_to_canvas(self):
        """Scala l'immagine per riempire il canvas mantenendo le proporzioni."""
        if self._pil_img is None:
            return
        self.update_idletasks()
        cw = self.winfo_width()
        ch = self.winfo_height()

        # Se il canvas non è ancora visibile, ritenta dopo un breve delay
        if cw <= 1 or ch <= 1:
            self.after(50, self._fit_to_canvas)
            return

        iw, ih = self._pil_img.size
        self._zoom     = min(cw / iw, ch / ih)
        self._offset_x = (cw - iw * self._zoom) / 2
        self._offset_y = (ch - ih * self._zoom) / 2
        self._first_render_done = True
        self._redraw()

    def _redraw(self):
        if self._pil_img is None:
            return
        self.update_idletasks()
        cw = self.winfo_width()  or 700
        ch = self.winfo_height() or 450

        iw, ih   = self._pil_img.size
        new_w    = max(1, int(iw * self._zoom))
        new_h    = max(1, int(ih * self._zoom))
        img_copy = self._pil_img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        self._tk_img = ImageTk.PhotoImage(img_copy)
        self.delete("all")
        self.create_image(int(self._offset_x), int(self._offset_y),
                          anchor="nw", image=self._tk_img)

        # Overlay: livello zoom + hint comandi
        self.create_text(
            cw - 8, ch - 8,
            text=f"{int(self._zoom * 100)}%  •  🖱 rotella=zoom  drag=pan  2×clic=reset",
            anchor="se", fill=COLORS["text_secondary"], font=FONT_SMALL,
        )

    def _draw_placeholder(self, text: str):
        self.update_idletasks()
        cw = self.winfo_width()  or 700
        ch = self.winfo_height() or 450
        self.create_text(cw // 2, ch // 2, text=text,
                         fill=COLORS["text_secondary"], font=FONT_BODY)


# ── MainWindow ────────────────────────────────────────────────────────────────

class MainWindow:

    def __init__(self, root: tk.Tk, controller):
        self.root       = root
        self.controller = controller

        self._pil_img_originale = None
        self._pil_img_lego      = None
        self._pil_img_reticolo  = None

        self._setup_window()
        self._build_ui()
        self._register_callbacks()

    # ------------------------------------------------------------------ #
    #  SETUP                                                               #
    # ------------------------------------------------------------------ #

    def _setup_window(self):
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.configure(bg=COLORS["bg_dark"])
        self.root.resizable(True, True)

    def _register_callbacks(self):
        self.controller.set_on_progress(self._on_progress)
        self.controller.set_on_complete(self._on_complete)
        self.controller.set_on_error(self._on_error)

    # ------------------------------------------------------------------ #
    #  COSTRUZIONE UI                                                      #
    # ------------------------------------------------------------------ #

    def _build_ui(self):
        self._build_menubar()
        self._build_header()
        main = tk.Frame(self.root, bg=COLORS["bg_dark"])
        main.pack(fill="both", expand=True, padx=16, pady=8)
        self._build_controls_panel(main)
        self._build_preview_panel(main)
        self._build_statusbar()

    def _build_menubar(self):
        menubar   = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="💾  Salva progetto",       command=self._on_salva_progetto)
        file_menu.add_command(label="📂  Apri progetto",        command=self._on_apri_progetto)
        file_menu.add_separator()
        file_menu.add_command(label="🖼  Salva reticolo",       command=self._on_salva_reticolo)
        file_menu.add_command(label="📄  Genera PDF istruzioni", command=self._on_genera_pdf_click)
        file_menu.add_separator()
        file_menu.add_command(label="Esci",                     command=self.root.quit)
        menubar.add_cascade(label="File", menu=file_menu)
        self.root.config(menu=menubar)

    def _build_header(self):
        h = tk.Frame(self.root, bg=COLORS["bg_medium"], pady=12)
        h.pack(fill="x")
        tk.Label(h, text="🧱 Lego Mosaic Generator",
                 bg=COLORS["bg_medium"], fg=COLORS["accent"],
                 font=FONT_TITLE).pack(side="left", padx=20)
        tk.Label(h, text=f"v{APP_VERSION}",
                 bg=COLORS["bg_medium"], fg=COLORS["text_secondary"],
                 font=FONT_SMALL).pack(side="left")

    def _build_controls_panel(self, parent):
        panel = tk.Frame(parent, bg=COLORS["bg_medium"], width=270, padx=14, pady=14)
        panel.pack(side="left", fill="y", padx=(0, 10))
        panel.pack_propagate(False)

        # --- Immagine input ---
        tk.Label(panel, text="🖼 Immagine da elaborare",
                 bg=COLORS["bg_medium"], fg=COLORS["text_secondary"],
                 font=FONT_SMALL).pack(anchor="w")
        row_img = tk.Frame(panel, bg=COLORS["bg_medium"])
        row_img.pack(fill="x", pady=(2, 10))
        self.image_path_var = tk.StringVar()
        tk.Entry(row_img, textvariable=self.image_path_var,
                 bg=COLORS["bg_light"], fg=COLORS["text_primary"],
                 font=FONT_SMALL, relief="flat", bd=4).pack(side="left", fill="x", expand=True)
        tk.Button(row_img, text="...", command=self._on_select_image,
                  bg=COLORS["bg_light"], fg=COLORS["text_primary"],
                  font=FONT_SMALL, relief="flat", padx=6, cursor="hand2").pack(side="right")

        # --- Scala + anteprima live ---
        tk.Label(panel, text=f"🔍 Scala riduzione (default: {DEFAULT_SCALE})",
                 bg=COLORS["bg_medium"], fg=COLORS["text_secondary"],
                 font=FONT_SMALL).pack(anchor="w")
        self.scale_var = tk.DoubleVar(value=DEFAULT_SCALE)
        tk.Entry(panel, textvariable=self.scale_var,
                 bg=COLORS["bg_light"], fg=COLORS["text_primary"],
                 font=FONT_BODY, relief="flat", bd=4).pack(fill="x", pady=(2, 2))

        # Label dimensioni risultanti — aggiornata in tempo reale
        self.scale_preview_label = tk.Label(
            panel, text="",
            bg=COLORS["bg_medium"], fg=COLORS["accent"], font=FONT_SMALL
        )
        self.scale_preview_label.pack(anchor="w", pady=(0, 10))

        # trace: si aggiorna ad ogni modifica di scala o percorso immagine
        self.scale_var.trace_add("write", self._update_scale_preview)
        self.image_path_var.trace_add("write", self._update_scale_preview)

        # --- Modalità colore ---
        tk.Label(panel, text="🎨 Modalità colore",
                 bg=COLORS["bg_medium"], fg=COLORS["text_secondary"],
                 font=FONT_SMALL).pack(anchor="w")
        self.color_mode_var = tk.StringVar(value="RGB")
        cf = tk.Frame(panel, bg=COLORS["bg_medium"])
        cf.pack(anchor="w", pady=(2, 10))
        for mode in ["RGB", "LAB"]:
            tk.Radiobutton(cf, text=mode, variable=self.color_mode_var, value=mode,
                           bg=COLORS["bg_medium"], fg=COLORS["text_primary"],
                           selectcolor=COLORS["bg_light"],
                           activebackground=COLORS["bg_medium"],
                           font=FONT_BODY).pack(side="left", padx=(0, 10))

        tk.Frame(panel, bg=COLORS["bg_light"], height=1).pack(fill="x", pady=10)

        # --- Bottone avvia ---
        self.btn_avvia = tk.Button(
            panel, text="▶  Genera Mosaico",
            command=self._on_avvia_click,
            bg=COLORS["accent"], fg="white",
            font=FONT_SUBTITLE, relief="flat",
            padx=10, pady=8, cursor="hand2"
        )
        self.btn_avvia.pack(fill="x", pady=(0, 8))

        # --- Progress bar ---
        self.progress_var = tk.IntVar(value=0)
        ttk.Progressbar(panel, variable=self.progress_var, maximum=100).pack(fill="x", pady=(0, 4))
        self.progress_label = tk.Label(
            panel, text="",
            bg=COLORS["bg_medium"], fg=COLORS["text_secondary"], font=FONT_SMALL
        )
        self.progress_label.pack(anchor="w")

        tk.Frame(panel, bg=COLORS["bg_light"], height=1).pack(fill="x", pady=10)

        # --- Statistiche ---
        tk.Label(panel, text="📊 Statistiche",
                 bg=COLORS["bg_medium"], fg=COLORS["text_secondary"],
                 font=FONT_SMALL).pack(anchor="w")
        self.stats_label = tk.Label(
            panel, text="—",
            bg=COLORS["bg_medium"], fg=COLORS["text_primary"],
            font=FONT_SMALL, justify="left", wraplength=230
        )
        self.stats_label.pack(anchor="w", pady=(4, 0))

        # --- Salva / Apri progetto ---
        tk.Frame(panel, bg=COLORS["bg_light"], height=1).pack(fill="x", pady=10)
        btn_row = tk.Frame(panel, bg=COLORS["bg_medium"])
        btn_row.pack(fill="x")

        self.btn_salva_progetto = tk.Button(
            btn_row, text="💾 Salva progetto",
            command=self._on_salva_progetto,
            bg=COLORS["bg_light"], fg=COLORS["text_primary"],
            font=FONT_SMALL, relief="flat", padx=8, pady=5,
            cursor="hand2", state="disabled"
        )
        self.btn_salva_progetto.pack(side="left", fill="x", expand=True, padx=(0, 4))

        tk.Button(
            btn_row, text="📂 Apri progetto",
            command=self._on_apri_progetto,
            bg=COLORS["bg_light"], fg=COLORS["text_primary"],
            font=FONT_SMALL, relief="flat", padx=8, pady=5, cursor="hand2"
        ).pack(side="left", fill="x", expand=True)

        # --- Genera PDF istruzioni ---
        tk.Frame(panel, bg=COLORS["bg_light"], height=1).pack(fill="x", pady=10)

        tk.Label(panel, text="📄 Istruzioni montaggio PDF",
                 bg=COLORS["bg_medium"], fg=COLORS["text_secondary"],
                 font=FONT_SMALL).pack(anchor="w")

        # Campo righe per pagina
        rpp_row = tk.Frame(panel, bg=COLORS["bg_medium"])
        rpp_row.pack(fill="x", pady=(2, 6))
        tk.Label(rpp_row, text="Righe/pagina:",
                 bg=COLORS["bg_medium"], fg=COLORS["text_secondary"],
                 font=FONT_SMALL).pack(side="left")
        self.righe_per_pagina_var = tk.IntVar(value=1)
        tk.Spinbox(
            rpp_row, from_=1, to=20,
            textvariable=self.righe_per_pagina_var,
            width=4, font=FONT_SMALL,
            bg=COLORS["bg_light"], fg=COLORS["text_primary"],
            relief="flat", bd=4
        ).pack(side="left", padx=(6, 0))

        self.btn_genera_pdf = tk.Button(
            panel, text="📄  Genera PDF istruzioni",
            command=self._on_genera_pdf_click,
            bg=COLORS["accent"], fg="white",
            font=FONT_SMALL, relief="flat",
            padx=8, pady=6, cursor="hand2",
            state="disabled"   # abilitato solo dopo completamento elaborazione
        )
        self.btn_genera_pdf.pack(fill="x")

    def _build_preview_panel(self, parent):
        panel = tk.Frame(parent, bg=COLORS["bg_dark"])
        panel.pack(side="left", fill="both", expand=True)

        style = ttk.Style()
        style.configure("TNotebook", background=COLORS["bg_dark"])
        style.configure("TNotebook.Tab", background=COLORS["bg_medium"],
                        foreground=COLORS["text_primary"], padding=[10, 4])

        self.notebook = ttk.Notebook(panel)
        self.notebook.pack(fill="both", expand=True)

        self.tab_originale = tk.Frame(self.notebook, bg=COLORS["bg_dark"])
        self.tab_lego      = tk.Frame(self.notebook, bg=COLORS["bg_dark"])
        self.tab_reticolo  = tk.Frame(self.notebook, bg=COLORS["bg_dark"])

        self.notebook.add(self.tab_originale, text="  Originale  ")
        self.notebook.add(self.tab_lego,      text="  LEGO  ")
        self.notebook.add(self.tab_reticolo,  text="  Reticolo  ")

        # ZoomCanvas per ogni tab
        self.canvas_originale = ZoomCanvas(self.tab_originale, bg=COLORS["bg_dark"])
        self.canvas_originale.pack(fill="both", expand=True)

        self.canvas_lego = ZoomCanvas(self.tab_lego, bg=COLORS["bg_dark"])
        self.canvas_lego.pack(fill="both", expand=True)

        self.canvas_reticolo = ZoomCanvas(self.tab_reticolo, bg=COLORS["bg_dark"])
        self.canvas_reticolo.pack(fill="both", expand=True)

        self.canvas_originale.clear("Seleziona un'immagine")
        self.canvas_lego.clear("L'anteprima LEGO apparirà qui")
        self.canvas_reticolo.clear("Il reticolo apparirà qui")

    def _build_statusbar(self):
        bar = tk.Frame(self.root, bg=COLORS["bg_medium"], pady=4)
        bar.pack(fill="x", side="bottom")
        self.status_label = tk.Label(
            bar, text="Pronto.",
            bg=COLORS["bg_medium"], fg=COLORS["text_secondary"], font=FONT_SMALL
        )
        self.status_label.pack(side="left", padx=12)

    # ------------------------------------------------------------------ #
    #  ANTEPRIMA SCALA IN TEMPO REALE                                      #
    # ------------------------------------------------------------------ #

    def _update_scale_preview(self, *_):
        """
        Aggiorna la label con le dimensioni risultanti ogni volta che
        l'utente modifica la scala o seleziona una nuova immagine.
        """
        if self._pil_img_originale is None:
            self.scale_preview_label.config(text="")
            return
        try:
            scale = float(self.scale_var.get())
            if scale <= 0:
                raise ValueError
            iw, ih = self._pil_img_originale.size
            new_w  = max(1, int(iw * scale))
            new_h  = max(1, int(ih * scale))
            self.scale_preview_label.config(
                text=f"→ {new_w} × {new_h} px  ({new_w * new_h:,} pixel totali)",
                fg=COLORS["accent"],
            )
        except (ValueError, tk.TclError):
            self.scale_preview_label.config(text="⚠ valore non valido", fg=COLORS["danger"])

    # ------------------------------------------------------------------ #
    #  HANDLER EVENTI                                                      #
    # ------------------------------------------------------------------ #

    def _on_select_image(self):
        path = filedialog.askopenfilename(
            title="Seleziona immagine",
            filetypes=[("Immagini", "*.png *.jpg *.jpeg *.bmp *.gif"), ("Tutti", "*.*")]
        )
        if path:
            self.image_path_var.set(path)
            self._pil_img_originale = Image.open(path)
            self.canvas_originale.set_image(self._pil_img_originale)
            info = self.controller.get_info_immagine(path)
            self.status_label.config(
                text=f"Immagine: {info['larghezza']}×{info['altezza']} px  |  "
                     f"{info['modalita_colore']}  |  "
                     f"{info.get('dimensione_file_bytes', 0) // 1024} KB"
            )

    def _on_avvia_click(self):
        image_path  = self.image_path_var.get()
        if not image_path:
            messagebox.showwarning("Attenzione", "Seleziona un'immagine prima di procedere.")
            return

        self.btn_avvia.config(state="disabled")
        self.btn_salva_progetto.config(state="disabled")
        self.btn_genera_pdf.config(state="disabled")

        def run():
            try:
                self.controller.inizializza_database()
                self.controller.elabora_immagine(
                    image_path=image_path,
                    scale=self.scale_var.get(),
                    color_mode=self.color_mode_var.get(),
                )
            except Exception:
                pass
            finally:
                self.root.after(0, lambda: self.btn_avvia.config(state="normal"))

        threading.Thread(target=run, daemon=True).start()

    def _on_salva_reticolo(self):
        if not self.controller.mosaic or not self.controller.mosaic.img_reticolo:
            messagebox.showinfo("Info", "Nessun reticolo da salvare.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg")],
            title="Salva reticolo"
        )
        if path:
            self.controller.mosaic.img_reticolo.save(path)
            self.status_label.config(text=f"✅ Reticolo salvato: {path}")

    def _on_genera_pdf_click(self):
        """
        Genera il PDF delle istruzioni di montaggio e lo salva in data/.
        Gira in un thread separato per non bloccare la UI.
        """
        self.btn_genera_pdf.config(state="disabled")
        self.status_label.config(text="⏳ Generazione PDF in corso...")

        righe = self.righe_per_pagina_var.get()

        def run():
            try:
                pdf_path = self.controller.genera_pdf(righe_per_pagina=righe)
                self.root.after(0, lambda: self._on_pdf_complete(pdf_path))
            except Exception as e:
                msg = str(e)   # "e" non esiste piu' quando la lambda viene eseguita
                self.root.after(0, lambda: self._on_pdf_error(msg))
            finally:
                self.root.after(0, lambda: self.btn_genera_pdf.config(state="normal"))

        threading.Thread(target=run, daemon=True).start()

    def _on_pdf_complete(self, pdf_path: str):
        self.status_label.config(text=f"✅ PDF salvato: {pdf_path}")
        if messagebox.askyesno("PDF generato",
                               f"PDF salvato in:\n{pdf_path}\n\nVuoi aprirlo ora?"):
            import subprocess, sys, os
            if sys.platform == "win32":
                os.startfile(pdf_path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", pdf_path])
            else:
                subprocess.Popen(["xdg-open", pdf_path])

    def _on_pdf_error(self, msg: str):
        self.status_label.config(text=f"❌ Errore PDF: {msg}")
        messagebox.showerror("Errore generazione PDF", msg)

    # ------------------------------------------------------------------ #
    #  SALVATAGGIO / CARICAMENTO PROGETTO                                  #
    # ------------------------------------------------------------------ #

    def _on_salva_progetto(self):
        """
        Serializza il LegoMosaic completo in un file .lmosaic (pickle):
        immagini PIL, matrice numpy, statistiche e parametri di elaborazione.
        """
        if not self.controller.mosaic or not self.controller.mosaic.is_ready:
            messagebox.showinfo("Info", "Nessun progetto completato da salvare.")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".lmosaic",
            filetypes=[("Lego Mosaic Project", "*.lmosaic"), ("Tutti", "*.*")],
            title="Salva progetto"
        )
        if not path:
            return

        try:
            with open(path, "wb") as f:
                pickle.dump(self.controller.mosaic, f)
            self.status_label.config(text=f"✅ Progetto salvato: {path}")
        except Exception as e:
            messagebox.showerror("Errore salvataggio", str(e))

    def _on_apri_progetto(self):
        """
        Carica un file .lmosaic e ripristina tutte le anteprime
        e le statistiche senza rielaborare nulla.
        """
        path = filedialog.askopenfilename(
            filetypes=[("Lego Mosaic Project", "*.lmosaic"), ("Tutti", "*.*")],
            title="Apri progetto"
        )
        if not path:
            return

        try:
            with open(path, "rb") as f:
                mosaic = pickle.load(f)

            self.controller.mosaic = mosaic

            if mosaic.img_originale:
                self._pil_img_originale = mosaic.img_originale
                self.canvas_originale.set_image(mosaic.img_originale)
                self.image_path_var.set(mosaic.image_path)

            if mosaic.img_lego:
                self._pil_img_lego = mosaic.img_lego
                self.canvas_lego.set_image(mosaic.img_lego)

            if mosaic.img_reticolo:
                self._pil_img_reticolo = mosaic.img_reticolo
                self.canvas_reticolo.set_image(mosaic.img_reticolo)
                self.notebook.select(self.tab_reticolo)

            if mosaic.stats:
                s = mosaic.stats
                self.stats_label.config(text=(
                    f"Pixel totali: {s.pixel_totali}\n"
                    f"Pixel allocati: {s.pixel_allocati}\n"
                    f"Non allocati: {s.pixel_non_allocati}\n"
                    f"Pezzi totali: {s.pezzi_totali}"
                ))

            self.scale_var.set(mosaic.scale)
            self.btn_salva_progetto.config(state="normal")
            self.btn_genera_pdf.config(state="normal")
            self.status_label.config(text=f"✅ Progetto caricato: {path}")

        except Exception as e:
            messagebox.showerror("Errore apertura", f"File non valido o corrotto:\n{e}")

    # ------------------------------------------------------------------ #
    #  CALLBACK DAL CONTROLLER                                            #
    # ------------------------------------------------------------------ #

    def _on_progress(self, msg: str, pct: int):
        self.root.after(0, lambda: self._update_progress(msg, pct))

    def _update_progress(self, msg: str, pct: int):
        self.progress_var.set(pct)
        self.progress_label.config(text=msg)
        self.status_label.config(text=msg)

    def _on_complete(self, mosaic):
        self.root.after(0, lambda: self._update_ui_complete(mosaic))

    def _update_ui_complete(self, mosaic):
        if mosaic.img_lego:
            self._pil_img_lego = mosaic.img_lego
            self.canvas_lego.set_image(mosaic.img_lego)
            self.notebook.select(self.tab_lego)

        if mosaic.img_reticolo:
            self._pil_img_reticolo = mosaic.img_reticolo
            self.canvas_reticolo.set_image(mosaic.img_reticolo)

        if mosaic.stats:
            s = mosaic.stats
            self.stats_label.config(text=(
                f"Pixel totali: {s.pixel_totali}\n"
                f"Pixel allocati: {s.pixel_allocati}\n"
                f"Non allocati: {s.pixel_non_allocati}\n"
                f"Pezzi totali: {s.pezzi_totali}"
            ))

        self.btn_salva_progetto.config(state="normal")
        self.btn_genera_pdf.config(state="normal")
        self.status_label.config(text="✅ Mosaico completato!")

    def _on_error(self, msg: str):
        self.root.after(0, lambda: messagebox.showerror("Errore", msg))
        self.root.after(0, lambda: self.status_label.config(text=f"❌ Errore: {msg}"))
