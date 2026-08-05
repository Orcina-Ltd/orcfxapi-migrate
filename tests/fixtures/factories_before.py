import OrcFxAPI

oe = OrcFxAPI.oeVessel(1.0, 2.0, 3.0)
period = OrcFxAPI.SpecifiedPeriod(1.5, 4.5)  # comment preserved
ar = OrcFxAPI.arSpecifiedSections(1, 2)
spec = OrcFxAPI.MoveObjectDisplacementSpecification([1.0, 2.0, 3.0])
query = OrcFxAPI.RayleighStatisticsQuery(3.0, 4.5)
