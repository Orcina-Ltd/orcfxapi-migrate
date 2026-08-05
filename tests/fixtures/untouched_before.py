import OrcFxAPI
import othermodule

status = othermodule.stOK  # different base module: untouched
stOK = 5  # bare local with a legacy spelling: untouched
print(stOK)
value = OrcFxAPI.Model  # current name: untouched
