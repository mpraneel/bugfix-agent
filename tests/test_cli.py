import pytest

from bugfix.cli import main


def test_help_describes_the_tool(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])

    assert exit_info.value.code == 0
    assert "Fix failing Python tests" in capsys.readouterr().out
