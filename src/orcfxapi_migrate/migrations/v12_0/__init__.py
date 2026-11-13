"""Migration step targeting the OrcFxAPI 12.0 Python API refactor."""

from orcfxapi_migrate.engine import MigrationStep
from orcfxapi_migrate.migrations.v12_0.transformer import Migrator

step = MigrationStep(version="12.0", buildTransformer=Migrator)
