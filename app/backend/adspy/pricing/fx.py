"""Câmbio para reais: `to_brl(amount, currency, rates)`.

`rates` é o valor de `settings.fx_rates` (R$ por 1 unidade de cada moeda, mais `updated_at`).
Devolve `(valor em R$ arredondado em centavos, estimado)`:

- BRL passa direto (`estimated=False`), mesmo sem taxa na tabela;
- moeda com taxa: converte (`estimated=False`; a taxa é a da tela de Configurações);
- moeda vazia, desconhecida ou taxa inválida: `(None, True)`; quem chama decide o que mostrar;
- valor ausente ou inválido: `(None, True)`.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

_CENT = Decimal("0.01")


def to_decimal(value: Any) -> Decimal | None:
    """Número (int, float, Decimal ou texto com vírgula/ponto) como Decimal; None se não der."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        d = value
    else:
        try:
            d = Decimal(str(value).strip().replace(",", "."))
        except (InvalidOperation, ValueError):
            return None
    return d if d.is_finite() else None


def rate_for(currency: str | None, rates: Mapping[str, Any] | None) -> Decimal | None:
    """Taxa (R$ por unidade) da moeda; BRL = 1. None se a moeda não tem taxa válida."""
    codigo = (currency or "").strip().upper()
    if not codigo:
        return None
    if codigo == "BRL":
        return Decimal(1)
    taxa = to_decimal((rates or {}).get(codigo))
    return taxa if taxa is not None and taxa > 0 else None


def to_brl(
    amount: Any, currency: str | None, rates: Mapping[str, Any] | None
) -> tuple[Decimal | None, bool]:
    """Converte `amount` de `currency` para reais. Ver a docstring do módulo."""
    valor = to_decimal(amount)
    if valor is None:
        return None, True
    taxa = rate_for(currency, rates)
    if taxa is None:
        return None, True
    return (valor * taxa).quantize(_CENT, rounding=ROUND_HALF_UP), False
