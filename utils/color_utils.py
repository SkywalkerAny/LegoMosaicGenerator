"""
UTILS - color_utils
====================
Funzioni di conversione colore.
Nessuna dipendenza da Model, View o Controller.
"""


def rgb_to_lab(R: int, G: int, B: int) -> tuple:
    """
    Converte un colore sRGB (0-255) in CIELAB (D65).
    Ritorna: (L, a, b)
    """
    # 1. Normalizzazione (0–255 → 0–1)
    R = R / 255.0
    G = G / 255.0
    B = B / 255.0

    # 2. Rimozione gamma (sRGB → RGB lineare)
    def gamma_inverse(c):
        if c <= 0.04045:
            return c / 12.92
        else:
            return ((c + 0.055) / 1.055) ** 2.4

    R_lin = gamma_inverse(R)
    G_lin = gamma_inverse(G)
    B_lin = gamma_inverse(B)

    # 3. RGB lineare → XYZ (matrice sRGB, D65)
    X = R_lin * 0.4124 + G_lin * 0.3576 + B_lin * 0.1805
    Y = R_lin * 0.2126 + G_lin * 0.7152 + B_lin * 0.0722
    Z = R_lin * 0.0193 + G_lin * 0.1192 + B_lin * 0.9505

    X *= 100
    Y *= 100
    Z *= 100

    # 4. Normalizzazione rispetto al bianco D65
    Xn, Yn, Zn = 95.047, 100.000, 108.883

    x, y, z = X / Xn, Y / Yn, Z / Zn

    def f(t):
        if t > 0.008856:
            return t ** (1 / 3)
        else:
            return (7.787 * t) + (16 / 116)

    fx, fy, fz = f(x), f(y), f(z)

    # 5. Calcolo Lab
    L = (116 * fy) - 16
    a = 500 * (fx - fy)
    b = 200 * (fy - fz)

    return L, a, b
