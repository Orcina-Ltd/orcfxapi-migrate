"""Migration step targeting the OrcFxAPI 11.7 Python API refactor."""

from orcfxapi_migrate.engine import MigrationStep
from orcfxapi_migrate.migrations.v11_7.transformer import Migrator

step = MigrationStep(version="11.7", buildTransformer=Migrator)
