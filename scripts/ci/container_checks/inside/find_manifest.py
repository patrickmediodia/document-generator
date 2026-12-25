"""Says how many of Vite's manifests the app's served folder holds."""

import os
import pathlib

served = pathlib.Path(os.environ["DOCGEN_FRONTEND_DIR"])
print(len(list(served.rglob("manifest.json"))))
