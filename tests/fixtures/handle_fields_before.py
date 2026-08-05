import OrcFxAPI

params = OrcFxAPI.ViewParameters()
params.RelativeToObjectHandle = vessel.handle
params.DisturbanceVesselHandle = vessel.handle
point = OrcFxAPI.MoveObjectPoint()
point.ObjectHandle = buoy.handle
