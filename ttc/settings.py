"""Where the database and the downloaded files are. Both can be set from the environment."""

import os
from pathlib import Path

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://ttc:ttc@localhost:5432/ttc")
DATA = Path(os.environ.get("TTC_DATA", "data"))
