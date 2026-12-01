import importlib.util
import os
import sys

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_PKG_DIR = os.path.join(_BASE_DIR, "app")

if _BASE_DIR not in sys.path:
    sys.path.insert(0, _BASE_DIR)

if __name__ != "__main__" and not hasattr(sys.modules.get(__name__), "__path__"):
    # Vercel loads /var/task/app.py under module name "app".
    # Set __path__ so `from app.*` resolves to ./app/ and load app/__init__.py directly.
    __path__ = [_PKG_DIR]
    _init_path = os.path.join(_PKG_DIR, "__init__.py")
    _spec = importlib.util.spec_from_file_location("_campus_app_init", _init_path)
    if _spec is None or _spec.loader is None:
        raise ImportError(f"Could not load application package from {_init_path}")
    _init_mod = importlib.util.module_from_spec(_spec)
    sys.modules["_campus_app_init"] = _init_mod
    _spec.loader.exec_module(_init_mod)
    create_app = _init_mod.create_app
    seed_campus_data = _init_mod.seed_campus_data
else:
    import sys

    # Disambiguate the root entry module from the `app/` Flask package. This
    # prevents Flask's reloader and module-based runners from binding `app`
    # to this file instead of the application package.
    if "app" in sys.modules and not hasattr(sys.modules["app"], "__path__"):
        del sys.modules["app"]

    from app import create_app, seed_campus_data  # noqa: F401

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
