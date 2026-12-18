"""Studio interface components for PyMieSimX."""

__all__ = ["OpticalSetupGUI", "create_studio_app", "create_dash_app"]


def __getattr__(name: str):
    """Load the application lazily for computational-only imports."""
    if name in __all__:
        from PyMieSimX.gui.interface import OpticalSetupGUI, create_dash_app, create_studio_app

        return {"OpticalSetupGUI": OpticalSetupGUI, "create_studio_app": create_studio_app, "create_dash_app": create_dash_app}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
