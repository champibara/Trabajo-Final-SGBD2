"""Reconstruccion del indicador de empleo informal (equivalente a OCUPINF) para ENAHO 2021-2025.

Por que existe: el INEI incluye OCUPINF en el modulo 500 de 2021-2023, pero no en 2024 ni 2025.
Aqui se aplica una regla basada en variables que si existen los cinco anios y se valida contra
el OCUPINF oficial de 2021-2023.

Regla (1 = informal, 2 = formal), solo para ocupados (OCU500 = 1):
  1. Trabajador familiar no remunerado (P507 = 5) u "otro" (P507 = 7)      -> informal
  2. Negocio o unidad sin RUC (P510A1 = 3), cualquier categoria            -> informal (sector informal)
  3. Asalariado u obrero o trabajador del hogar (P507 = 3, 4, 6) sin
     seguro de salud pagado por su centro de trabajo (modulo 400,
     P419Ak = 1 en alguno de los 8 sistemas de seguro, k = 1..8)           -> informal
  4. Todo lo demas                                                         -> formal

Uso:
  python reconstruir_ocupinf.py <carpeta_csv> <carpeta_salida>
  <carpeta_csv> contiene las carpetas 759-Modulo04, 759-Modulo05, 784-..., 906-..., 966-..., 1031-...
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    2021: ("759-Modulo05/Enaho01a-2021-500.csv", "759-Modulo04/Enaho01a-2021-400.csv", ","),
    2022: ("784-Modulo05/Enaho01a-2022-500.csv", "784-Modulo04/Enaho01a-2022-400.csv", ","),
    2023: ("906-Modulo05/Enaho01a-2023-500.csv", "906-Modulo04/Enaho01A-2023-400.csv", ","),
    2024: ("966-Modulo05/Enaho01a-2024-500.csv", "966-Modulo04/Enaho01A-2024-400.csv", ","),
    2025: ("1031-Modulo05/Enaho01a-2025-500.csv", "1031-Modulo04/Enaho01A-2025-400.csv", ";"),
}
KEY = ["CONGLOME", "VIVIENDA", "HOGAR", "CODPERSO"]
PAYERS = [f"P419A{i}" for i in range(1, 9)]
INS = [f"P419{i}" for i in range(1, 9)]


def load(year, base):
    f5, f4, sep = FILES[year]
    h5 = pd.read_csv(base / f5, sep=sep, encoding="latin-1", nrows=0).columns
    cols5 = KEY + ["OCU500", "P507", "P510A1", "FAC500A"] + (["OCUPINF"] if "OCUPINF" in h5 else [])
    a = pd.read_csv(base / f5, sep=sep, encoding="latin-1", usecols=cols5, dtype=str)
    b = pd.read_csv(base / f4, sep=sep, encoding="latin-1", usecols=KEY + INS + PAYERS, dtype=str)
    for d in (a, b):
        for c in d.columns:
            d[c] = d[c].str.strip().replace("", pd.NA)
    m = a.merge(b, on=KEY, how="left", validate="1:1")
    m = m[m["OCU500"].eq("1")].copy()
    m["w"] = pd.to_numeric(m["FAC500A"].str.replace(",", "."), errors="coerce")
    m.insert(0, "ANIO", year)
    return m


def reconstruct(df):
    """Devuelve 1 (informal) o 2 (formal) para cada fila."""
    p507 = df["P507"]
    employer_pays = pd.Series(False, index=df.index)
    for c in PAYERS:
        employer_pays |= df[c].eq("1")
    informal = p507.isin(["5", "7"])
    informal |= df["P510A1"].eq("3")
    informal |= p507.isin(["3", "4", "6"]) & ~employer_pays
    return np.where(informal, 1, 2)


def main(base, out):
    base, out = Path(base), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    flags, summary = [], []
    for y in FILES:
        df = load(y, base)
        df["OCUPINF_RECONSTRUIDO"] = reconstruct(df)
        w = df["w"]
        row = {"anio": y, "ocupados_muestra": len(df),
               "tasa_reconstruida_%": round(w[df["OCUPINF_RECONSTRUIDO"] == 1].sum() / w.sum() * 100, 2)}
        if "OCUPINF" in df.columns:
            off = df["OCUPINF"].astype(float)
            ok = (off == df["OCUPINF_RECONSTRUIDO"]) & off.notna()
            row.update({"tasa_oficial_%": round(w[off == 1].sum() / w.sum() * 100, 2),
                        "coincidencia_%": round(ok.mean() * 100, 2),
                        "coincidencia_ponderada_%": round(w[ok].sum() / w.sum() * 100, 2)})
        summary.append(row)
        flags.append(df[["ANIO"] + KEY + ["OCUPINF_RECONSTRUIDO"]])
    pd.concat(flags).to_csv(out / "ocupinf_reconstruido.csv", index=False, encoding="utf-8-sig")
    res = pd.DataFrame(summary)
    res.to_csv(out / "ocupinf_validacion.csv", index=False, encoding="utf-8-sig")
    print(res.to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
