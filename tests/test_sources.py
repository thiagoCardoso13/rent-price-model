import pytest

from rentmodel.sources import ine_code, quarter_of


def test_disjoint_quarters_only():
    assert [quarter_of(p) for p in ("gener-març", "abril-juny", "juliol-setembre")] == [1, 2, 3]
    assert quarter_of("octubre-desembre") == 4


@pytest.mark.parametrize("period", ["gener-juny", "gener-setembre", "gener-desembre"])
def test_cumulative_periods_are_not_quarters(period):
    assert quarter_of(period) is None


def test_ine_code_is_first_five_digits():
    assert ine_code("0824010007") == "08240"


def test_ine_code_rejects_bad_input():
    with pytest.raises(ValueError):
        ine_code("08240")
