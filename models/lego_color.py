"""
MODEL - LegoColor
==================
Rappresenta un colore LEGO disponibile nel catalogo.
Contiene le coordinate RGB e LAB per il calcolo della distanza cromatica.
"""

from dataclasses import dataclass


@dataclass
class LegoColor:
    id: str
    nome: str
    dimensione: str
    R: int
    G: int
    B: int
    alpha: float
    luminosita: float
    L: float
    a: float
    b: float

    @property
    def rgb(self) -> tuple:
        return (self.R, self.G, self.B)

    @property
    def lab(self) -> tuple:
        return (self.L, self.a, self.b)

    def __repr__(self):
        return f"LegoColor(id='{self.id}', nome='{self.nome}', rgb={self.rgb})"
