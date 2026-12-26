"""Run once against the real sandbox:  TMS_KEY=... python -m scripts.smoke
Prints response shapes so the assumptions in app/tms.py can be checked."""
import os
from app.tms import TMSClient, WriteStore

c = TMSClient(os.environ["TMS_KEY"], WriteStore(":memory:"))
page = c.ndr(status="open", page=1, per_page=2)
print("PAGE:", page)
first = next(c.iter_ndr())
print("SHIPMENT:", c.shipment(first["awb"]))
print("PINCODE:", c.pincode(first["address"]["pincode"]))
