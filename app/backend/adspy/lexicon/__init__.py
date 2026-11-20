"""Léxico de nichos sensíveis (plano v5): normalização, casamento e carga.

Importação leve: `store` (banco) e `static` (semente) ficam nos próprios módulos.
"""

from adspy.lexicon.match import Hit, Lexicon, compile_lexicon, match_terms, match_text
from adspy.lexicon.normalize import deobfuscate, normalize_plain, normalize_term

__all__ = [
    "Hit",
    "Lexicon",
    "compile_lexicon",
    "deobfuscate",
    "match_terms",
    "match_text",
    "normalize_plain",
    "normalize_term",
]
