"""Registry of migration steps.

Ordered oldest first: a codebase written against any past OrcFxAPI
version is brought fully up to date by applying every step in turn.
When a future OrcFxAPI version needs its own migration, add a sibling
package alongside v12_0 and append its step here.
"""

from orcfxapi_migrate.migrations.v12_0 import step as v12_0Step

MIGRATIONS = [v12_0Step]
