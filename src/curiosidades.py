"""Banco y selección de los datos curiosos de una página."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml

TIPO = "curiosidad"
FRASE = "frase"

# La mezcla de foto y frase del día: 6 con foto, 3 con frase. Pedido del
# usuario el 2026-12-03, en reemplazo de la alternancia mitad y mitad de
# antes (`toca_curiosidad`, que miraba si el ÚLTIMO post había sido foto).
# Repartidas parejo y no en bloque -cada tercer turno es frase, no los tres
# últimos del día- para que no queden siete fotos seguidas.
#
# Nueve posiciones porque `posts_por_dia` de Luis Del Carpio es 9: si algún
# día cambia esa cantidad, este patrón tiene que cambiar con ella, igual que
# `fondos` tiene que alcanzar para los turnos del día.
PATRON_TIPO = (TIPO, TIPO, FRASE) * 3


def tipo_del_turno(dia, hora: int, horas: Optional[List[int]] = None) -> str:
    """Si a ESE turno le toca foto o frase.

    Misma cuenta que `diseno.estilo_del_turno` y `diseno.fondo_del_turno`
    -la fecha y la hora deciden, no el orden en que se publica- y por eso
    comparte la función con ellas (`diseno.rotar`) en vez de copiarla: una
    cuenta copiada es una cuenta que un día se desincroniza de la original.
    """
    from . import diseno
    return diseno.rotar(list(PATRON_TIPO), dia, hora, horas)


@dataclass
class Curiosidad:
    id: str
    lugar: str
    texto: str
    detalle: str
    fuente: str
    foto: Path
    credito: str
    foto_fuente: str
    licencia: str
    destacar: list[str] = field(default_factory=list)
    pregunta: str = ""

    def caption(self) -> str:
        credito = f"Foto recortada de {self.credito} · {self.licencia} · {self.foto_fuente}"
        return "\n\n".join(p for p in (self.pregunta, self.lugar, self.detalle, credito) if p)


def leer(ruta: Path) -> list[Curiosidad]:
    banco = []
    ids = set()
    for entrada in yaml.safe_load(ruta.read_text(encoding="utf-8")):
        dato = Curiosidad(**dict(entrada, foto=ruta.parent / entrada["foto"]))
        if not dato.id.startswith("mundo-") or dato.id in ids:
            raise ValueError(f"ID de curiosidad inválido o repetido: {dato.id}")
        if not dato.foto.is_file():
            raise ValueError(f"Falta la foto de {dato.id}: {dato.foto}")
        ids.add(dato.id)
        banco.append(dato)
    return banco


def siguiente(banco: list[Curiosidad], ya: dict) -> Curiosidad | None:
    return next((dato for dato in banco if dato.id not in ya), None)
