from rfem.client import MockRfemClient
from rfem.tools import get_active_model_info, run_calculation


def test_get_active_model_info_returns_model_metadata() -> None:
    result = get_active_model_info(MockRfemClient())

    assert result["model_name"] == "demo.rf6"
    assert result["status"] == "ready"


def test_run_calculation_returns_calculation_summary() -> None:
    result = run_calculation(MockRfemClient())

    assert result["status"] == "ok"
    assert result["calculation_id"].startswith("calc_")
