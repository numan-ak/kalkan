import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_package_imports():
    import gateway

    assert gateway.__version__
