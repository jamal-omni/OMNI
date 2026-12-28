"""OMNI - One Mind, Many Instruments."""
__version__="0.1.1-dev"
try:
    from ._build_revision import REVISION
except ImportError:
    REVISION="source checkout"
