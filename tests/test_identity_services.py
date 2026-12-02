from types import SimpleNamespace as Item
import unittest
from unittest.mock import AsyncMock
from kestrel_drop import devices

class ServiceIdentityTests(unittest.IsolatedAsyncioTestCase):
    def client(self,conflict=False):
        model=Item(uuid=devices.MODEL_UUID,handle=1);serial=Item(uuid=devices.SERIAL_UUID,handle=2)
        other=Item(uuid=devices.SERIAL_UUID,handle=3)
        service=Item(uuid='0000180a-0000-1000-8000-00805f9b34fb',characteristics=[model,serial])
        duplicate=Item(uuid='0000180a-0000-1000-8000-00805f9b34fb' if conflict else devices.DROP_SERVICE,characteristics=[other])
        async def read(characteristic):
            if isinstance(characteristic,str):raise ValueError('Multiple Characteristics with this UUID')
            return {1:b'Kestrel DROP 3',2:b'123',3:b'999'}[characteristic.handle]
        return Item(services=[service,duplicate],read_gatt_char=AsyncMock(side_effect=read))
    async def test_vendor_duplicate_uses_standard_service_handles_and_verifies_serial(self):
        from test_official import FakeControl
        with FakeControl().patches():identity=await devices.read_identity(self.client())
        self.assertTrue(identity['identity_verified']);self.assertEqual(identity['serial'],'123')
    async def test_conflicting_standard_handles_are_rejected(self):
        from test_official import FakeControl
        with FakeControl().patches():identity=await devices.read_identity(self.client(True))
        self.assertFalse(identity['identity_verified']);self.assertIn('冲突',identity['identity_errors']['serial'])
