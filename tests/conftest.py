import pytest

import run_all


@pytest.fixture(scope="session")
def pipeline(tmp_path_factory):
    """Run the whole pipeline once, in a temporary folder."""
    root = tmp_path_factory.mktemp("cockpit")
    result = run_all.run(root / "raw", root / "dashboards", root / "cockpit.png")
    result["root"] = root
    return result
