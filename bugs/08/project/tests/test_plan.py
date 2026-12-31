from buildplan.order import build_order
from buildplan.plan import show_plan


def test_order():
    assert build_order({"app": ["lib"], "lib": ["core"]}) == ["core", "lib", "app"]


def test_single_step():
    assert show_plan("app:") == "1. app"


def test_dependencies_come_first():
    steps = [line.split()[1] for line in show_plan("app: lib, core\nlib: core").splitlines()]
    assert steps == ["core", "lib", "app"]
