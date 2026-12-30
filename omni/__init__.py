"""OMNI - One Mind, Many Instruments."""
__version__="0.1.1-rc.3"
try:
    from ._build_revision import REVISION
except ImportError:
    REVISION="source checkout"
