"""Registry of migration steps.

Ordered oldest first: a codebase written against any past OrcFxAPI
version is brought fully up to date by applying every step in turn.
When a future OrcFxAPI version needs its own migration, add a sibling
package alongside v11_7 and append its step here.
"""

from orcfxapi_migrate.migrations.v11_7 import step as v11_7Step

MIGRATIONS = [v11_7Step]
