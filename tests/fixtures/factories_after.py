import OrcFxAPI

oe = OrcFxAPI.ObjectExtra.Vessel(1.0, 2.0, 3.0)
period = OrcFxAPI.Period.Specified(1.5, 4.5)  # comment preserved
ar = OrcFxAPI.ArclengthRange.SpecifiedSections(1, 2)
spec = OrcFxAPI.MoveObjectSpecification.FromDisplacement([1.0, 2.0, 3.0])
query = OrcFxAPI.ExtremeStatisticsQuery.Rayleigh(3.0, 4.5)
