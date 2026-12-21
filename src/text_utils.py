"""
text_utils.py
==============
Normalización y formateo de textos antes de persistirlos en MySQL.
Objetivo: evitar MAYÚSCULAS SOSTENIDAS y estandarizar cómo se guardan
nombres, cuentas y productos, sin tocar la capa de vistas.

Uso: se llama SIEMPRE desde database.py, justo antes del INSERT/UPDATE
(nunca desde los Entry de las views), para que la regla se aplique sin
importar por dónde entre el dato (formulario, importación, script, etc).
"""

import re

# Conectores que en español NO se capitalizan en un Title Case,
# salvo que sean la primera palabra del texto.
_CONECTORES_ES = {
    "de", "del", "la", "las", "los", "y", "e", "en", "a", "al", "con", "el",
}


def _limpiar_espacios(texto: str) -> str:
    """Colapsa espacios múltiples/tabs y recorta bordes."""
    if not texto:
        return ""
    return re.sub(r"\s+", " ", str(texto)).strip()


def _capitalizar_palabra(palabra: str) -> str:
    """Capitaliza una palabra respetando compuestos con guión (ej. 'jose-maria' -> 'Jose-Maria')."""
    if not palabra:
        return palabra
    partes = palabra.split("-")
    return "-".join(p[:1].upper() + p[1:] if p else p for p in partes)


def formatear_titulo_es(texto: str) -> str:
    """
    Title Case inteligente en español para nombres/cuentas.
    Capitaliza cada palabra excepto conectores comunes (de, del, la, y...),
    a menos que sean la primera palabra del texto.

    "papá de hermanos RODRIGUEZ" -> "Papá de Hermanos Rodriguez"
    """
    texto = _limpiar_espacios(texto)
    if not texto:
        return texto
    palabras = texto.lower().split(" ")
    resultado = []
    for i, palabra in enumerate(palabras):
        if i > 0 and palabra in _CONECTORES_ES:
            resultado.append(palabra)
        else:
            resultado.append(_capitalizar_palabra(palabra))
    return " ".join(resultado)


def formatear_oracion_es(texto: str) -> str:
    """
    Sentence case: solo la primera letra en mayúscula, el resto en minúscula.
    Recomendado para nombres de productos de cantina.

    "EMPANADA DE QUESO" -> "Empanada de queso"
    """
    texto = _limpiar_espacios(texto)
    if not texto:
        return texto
    return texto[:1].upper() + texto[1:].lower()
