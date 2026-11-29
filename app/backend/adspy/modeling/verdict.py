"""Veredito de modelagem: dá para modelar, modelar com cuidado ou não modelar.

Junta em uma resposta só o que o app já mede e hoje fica espalhado:

- `creative_sensitive.do_not_model` (bandeira grave)  → **não modelar**;
- funil de telemedicina (vende consulta ou receita, não um produto) → **com cuidado**;
- funil de formulário de contato (clínica ou consultório captando paciente) → **com cuidado**;
- o resto, e o anúncio sem linha em `creative_sensitive` (foi avaliado e não é de nicho
  sensível) → **dá para modelar**.

O risco regulatório (`creative_sensitive.reg_risk` e `products.reg_risk`) não entra no veredito
(pedido do usuário, 24/11/2026): "com cuidado" só diz que o anúncio vende atendimento, não um
produto para revender.

Não chama a IA, não grava nada e não muda nota nenhuma: só lê o que a regra já decidiu. A nota de
modelagem continua dizendo se o anúncio vende e se o material está na mão.

A mesma regra existe em Python (`verdict`) e em SQL (`level_sql`), para o filtro e a contagem
baterem com o selo do cartão. Mudou uma, mude a outra: `tests/test_verdict.py` trava as duas.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from adspy.modeling.compliance import GENERIC_REASON, GRAVE_FLAGS, flag_label
from adspy.models import Creative, CreativeSensitive

CAN = "pode"
CAREFUL = "cuidado"
BLOCKED = "nao"
LEVELS: tuple[str, ...] = (CAN, CAREFUL, BLOCKED)

LABELS: dict[str, str] = {
    CAN: "Dá para modelar",
    CAREFUL: "Modelar com cuidado",
    BLOCKED: "Não modelar",
}

# Funis que vendem atendimento, não um produto para revender. O de WhatsApp fica de fora de
# propósito: na amostra de 23/11/2026 ele mistura clínica com produto pago na entrega.
SERVICE_FUNNELS: tuple[str, ...] = ("telemedicina", "lead_form")

REASON_SERVICE = "vende consulta ou receita (telemedicina), não um produto para revender"
REASON_LEAD = "capta contato para clínica ou consulta (formulário), não vende um produto"
SERVICE_REASONS: dict[str, str] = {"telemedicina": REASON_SERVICE, "lead_form": REASON_LEAD}


def verdict(
    *,
    do_not_model: bool = False,
    risk_flags: Iterable[str] | None = None,
    funnel_type: str | None = None,
) -> dict[str, Any]:
    """`{"level", "label", "reasons"}` a partir dos campos já gravados (todos opcionais: sem
    linha em `creative_sensitive`, chame sem nada e o veredito é "dá para modelar")."""
    flags = list(dict.fromkeys(risk_flags or []))
    if do_not_model:
        motivos = [flag_label(f) for f in GRAVE_FLAGS if f in flags] or [GENERIC_REASON]
        return _out(BLOCKED, motivos)

    if funnel_type in SERVICE_FUNNELS:
        return _out(CAREFUL, [SERVICE_REASONS[funnel_type]])
    return _out(CAN, [])


def _out(level: str, reasons: list[str]) -> dict[str, Any]:
    return {"level": level, "label": LABELS[level], "reasons": reasons}


def blocked_sql():
    """Condição SQL de "não modelar". Pede `outerjoin` com `CreativeSensitive`."""
    return func.coalesce(CreativeSensitive.do_not_model, False).is_(True)


def careful_sql():
    """Condição SQL de "com cuidado". Pede `outerjoin` com `CreativeSensitive`."""
    return and_(
        ~blocked_sql(),
        func.coalesce(CreativeSensitive.funnel_type, "").in_(SERVICE_FUNNELS),
    )


def level_sql():
    """O nível do veredito, em SQL (a mesma conta de `verdict`)."""
    return case((blocked_sql(), BLOCKED), (careful_sql(), CAREFUL), else_=CAN)


def verdicts_for(session: Session, creative_ids: Iterable[int]) -> dict[int, dict[str, Any]]:
    """Veredito de vários criativos com uma consulta só (para as grades de cartões)."""
    ids = list(dict.fromkeys(creative_ids))
    if not ids:
        return {}
    linhas = session.execute(
        select(
            Creative.id,
            CreativeSensitive.do_not_model,
            CreativeSensitive.risk_flags,
            CreativeSensitive.funnel_type,
        )
        .select_from(Creative)
        .outerjoin(CreativeSensitive, CreativeSensitive.creative_id == Creative.id)
        .where(Creative.id.in_(ids))
    ).all()
    return {
        cid: verdict(do_not_model=bool(bloqueado), risk_flags=flags, funnel_type=funil)
        for cid, bloqueado, flags, funil in linhas
    }
