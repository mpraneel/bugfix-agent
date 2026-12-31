import pytest

from buildplan.order import CycleError
from buildplan.plan import show_plan
from buildplan.reader import read_targets


@pytest.mark.parametrize(
    "text",
    [
        "app: lib, core\nlib: core",
        "app:lib,core\nlib:core",
        "  app : lib , core  \n\tlib\t:\tcore",
        "app: lib, , core,\n\n   \nlib: core, # the basics",
    ],
)
def test_spacing_does_not_matter(text):
    assert read_targets(text) == {"app": ["lib", "core"], "lib": ["core"]}
    assert show_plan(text) == "1. core\n2. lib\n3. app"


def test_names_keep_inner_spaces():
    assert read_targets("my app: my lib") == {"my app": ["my lib"]}


def test_cycles_are_found():
    with pytest.raises(CycleError):
        show_plan("a: b\nb: a")
