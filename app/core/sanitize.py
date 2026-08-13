from typing import Any

import numpy as np
import pandas as pd


def sanitizar_para_json(valor: Any) -> Any:
    """Converte recursivamente NaN/Infinity/NaT para None, tornando o valor 100% serializável em JSON."""
    if isinstance(valor, dict):
        return {k: sanitizar_para_json(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [sanitizar_para_json(v) for v in valor]
    if isinstance(valor, (np.floating, float)):
        f = float(valor)
        return None if (np.isnan(f) or np.isinf(f)) else f
    if isinstance(valor, (np.integer,)):
        return int(valor)
    if valor is pd.NaT:
        return None
    try:
        if pd.isna(valor):
            return None
    except (TypeError, ValueError):
        pass
    return valor
