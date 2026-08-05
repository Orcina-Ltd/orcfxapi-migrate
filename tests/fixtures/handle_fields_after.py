import OrcFxAPI

params = OrcFxAPI.ViewParameters()
params.RelativeToObject = vessel
params.DisturbanceVessel = vessel
point = OrcFxAPI.MoveObjectPoint()
point.Object = buoy
