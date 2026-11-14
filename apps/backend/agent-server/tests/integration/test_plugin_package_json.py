import pytest

from app.agent.plugin_runtime.package.trust import read_json


@pytest.mark.parametrize("number", [b"NaN", b"Infinity", b"-Infinity", b"1e999"])
def test_plugin_json_rejects_nonfinite_numbers(number):
    with pytest.raises(ValueError, match="invalidJsonNumber"):
        read_json(b'{"value":' + number + b"}")
