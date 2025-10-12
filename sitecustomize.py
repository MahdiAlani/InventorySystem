# Ensure third-party pytest plugins in the global environment do not interfere with this project's tests.
# Pytest checks this env var very early to skip auto-loading external plugins discovered via entry points.
import os
os.environ.setdefault("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
