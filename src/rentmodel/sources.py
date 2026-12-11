"""Where the data comes from, and the facts the rest of the code relies on."""

import re

SOCRATA = "https://analisi.transparenciacatalunya.cat"

# Incasòl rental deposit register: mean monthly rent per municipality and period.
RENT_URL = f"{SOCRATA}/resource/qww9-bvhh.csv?$limit=100000"
# Local entities of Catalonia: used only for the municipality -> comarca / province mapping.
ENTITIES_URL = (
    f"{SOCRATA}/resource/6nei-4b44.csv"
    "?$select=distinct%20codi_municipi,municipi,comarca,provincia&$limit=5000"
)
# INE Padrón, municipal population (table 29005). Large file (about 35 MB): filtered after download.
POPULATION_URL = "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/29005?nult=8&tip=AM"

# Disjoint quarters. The dataset also holds cumulative periods (Jan-Jun, Jan-Sep, Jan-Dec) that
# overlap them and must not be used as extra observations.
QUARTERS = {
    "gener-març": 1,
    "abril-juny": 2,
    "juliol-setembre": 3,
    "octubre-desembre": 4,
}
ANNUAL = "gener-desembre"


def quarter_of(period: str) -> int | None:
    """Quarter number (1-4) of a disjoint quarterly period, else None."""
    return QUARTERS.get(period)


def ine_code(entity_code: str) -> str:
    """5-digit INE municipality code from the 10-digit code of the entities dataset."""
    if not re.fullmatch(r"\d{10}", entity_code):
        raise ValueError(f"unexpected entity code: {entity_code!r}")
    return entity_code[:5]
