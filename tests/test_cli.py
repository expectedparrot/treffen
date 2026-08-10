import json

from click.testing import CliRunner

from treffen.cli import cli


def test_guide_is_json_by_default():
    result = CliRunner().invoke(cli, ["guide"])

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["status"] == "ok"
    assert payload["data"]["phases"] == ["consult", "elicit", "synthesize", "design", "close_out"]


def test_human_version():
    result = CliRunner().invoke(cli, ["--human", "version"])

    assert result.exit_code == 0
    assert result.output.strip() == "0.1.0"
