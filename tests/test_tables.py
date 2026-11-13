"""Sanity checks on the generated rename tables.

These are the tripwire against regenerating the tables from an OrcFxAPI
module whose deprecation metadata has been emptied or reshaped (for
example after the deprecation shims are eventually removed from
OrcFxAPI.py): the frozen tables in this package must keep describing the
full 12.0 rename set forever, whatever later OrcFxAPI versions remember.
"""

from orcfxapi_migrate.migrations.v12_0.tables import ENUM_CONSTS, FUNCTIONS, SINGLETONS


def test_table_sizes():
    assert len(SINGLETONS) == 3
    assert len(FUNCTIONS) == 30
    assert len(ENUM_CONSTS) > 300


def test_spot_checks():
    assert SINGLETONS["oeEndA"] == "ObjectExtra.LineEndA()"
    assert ENUM_CONSTS["stOK"] == "StatusCode.OK"
    assert ENUM_CONSTS["ot3DBuoy"] == "ObjectType.Buoy3D"
    assert ENUM_CONSTS["msNone"] == "PanelMeshSymmetry.none"
    assert FUNCTIONS["SpecifiedPeriod"] == "Period.Specified"
    assert FUNCTIONS["oeVessel"] == "ObjectExtra.Vessel"
    assert FUNCTIONS["MoveObjectGeneralRotationSpecification"] == (
        "MoveObjectSpecification.FromGeneralRotation"
    )


def test_no_name_appears_in_more_than_one_table():
    keys = list(SINGLETONS) + list(ENUM_CONSTS) + list(FUNCTIONS)
    assert len(keys) == len(set(keys))
