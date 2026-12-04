"""Tests for v0.7.0 features: FBD Editor, Simulator Pro, Trace/Record."""
import unittest


class TestFBDeditor(unittest.TestCase):
    """Test FBD Editor."""
    
    def test_import(self):
        from b3nb0x_plc.fbd_editor import (
            FBDProgram, FBDNetwork, FBDBlock, BlockType,
            BLOCK_LIBRARY, get_fbd_editor_html, handle_fbd_api
        )
        self.assertGreater(len(BLOCK_LIBRARY), 0)
    
    def test_fbd_program(self):
        from b3nb0x_plc.fbd_editor import FBDProgram, FBDBlock, BlockType, BlockPin
        
        prog = FBDProgram(name="Test FBD")
        net = prog.add_network()
        
        block = FBDBlock(
            type=BlockType.AND,
            name="AND1",
            inputs=[BlockPin(name="IN1", type="BOOL"), BlockPin(name="IN2", type="BOOL")],
            outputs=[BlockPin(name="OUT", type="BOOL", is_input=False)],
        )
        net.add_block(block)
        
        self.assertEqual(len(net.blocks), 1)
        self.assertEqual(block.type, BlockType.AND)
    
    def test_st_export(self):
        from b3nb0x_plc.fbd_editor import FBDProgram, FBDBlock, BlockType, BlockPin, FBDNetwork, FBDConnection
        
        prog = FBDProgram(name="TestExport")
        net = prog.add_network()
        
        in_block = FBDBlock(type=BlockType.VAR_IN, name="Input", x=100, y=100,
                           outputs=[BlockPin(name="OUT", type="REAL", is_input=False)])
        add_block = FBDBlock(type=BlockType.ADD, name="Add", x=300, y=100,
                            inputs=[BlockPin(name="IN1", type="REAL"), BlockPin(name="IN2", type="REAL")],
                            outputs=[BlockPin(name="OUT", type="REAL", is_input=False)])
        out_block = FBDBlock(type=BlockType.VAR_OUT, name="Output", x=500, y=100,
                            inputs=[BlockPin(name="IN", type="REAL")])
        
        net.blocks = [in_block, add_block, out_block]
        net.connections = [
            FBDConnection(from_block=in_block.id, from_pin="OUT", to_block=add_block.id, to_pin="IN1"),
        ]
        
        st = prog.to_st()
        self.assertIn("FUNCTION_BLOCK", st)
        self.assertIn("END_FUNCTION_BLOCK", st)


class TestSimulatorPro(unittest.TestCase):
    """Test Simulator Pro."""
    
    def test_import(self):
        from b3nb0x_plc.simulator_pro import (
            PLCSimulatorPro, SimulatedPLC, PLCType,
            get_simulator, handle_simulator_api
        )
        self.assertIsNotNone(PLCSimulatorPro)
    
    def test_create_plc(self):
        from b3nb0x_plc.simulator_pro import PLCSimulatorPro, PLCType
        
        sim = PLCSimulatorPro()
        plc = sim.create_plc("Test PLC", PLCType.S7_1500)
        
        self.assertEqual(plc.name, "Test PLC")
        self.assertEqual(plc.type, PLCType.S7_1500)
        self.assertGreater(len(plc.channels), 0)
    
    def test_io_operations(self):
        from b3nb0x_plc.simulator_pro import PLCSimulatorPro, PLCType
        
        sim = PLCSimulatorPro()
        plc = sim.create_plc("IO Test", PLCType.S7_1200)
        
        # Set input
        success = sim.set_input(plc.id, "DI_0", True)
        self.assertTrue(success)
        
        # Check channel
        ch = next(c for c in plc.channels if c.name == "DI_0")
        self.assertTrue(ch.value)
    
    def test_start_stop(self):
        from b3nb0x_plc.simulator_pro import PLCSimulatorPro, PLCType
        
        sim = PLCSimulatorPro()
        plc = sim.create_plc("Start Test", PLCType.LOGO)
        
        # Start
        success = sim.start_plc(plc.id)
        self.assertTrue(success)
        self.assertTrue(plc.running)
        
        # Stop
        success = sim.stop_plc(plc.id)
        self.assertTrue(success)
        self.assertFalse(plc.running)


class TestTraceRecord(unittest.TestCase):
    """Test Trace/Record system."""
    
    def test_import(self):
        from b3nb0x_plc.trace_record import (
            TraceRecorder, TraceSession, TraceVariable,
            TriggerMode, get_recorder, handle_trace_api
        )
        self.assertIsNotNone(TraceRecorder)
    
    def test_create_session(self):
        from b3nb0x_plc.trace_record import TraceRecorder, TraceVariable
        
        recorder = TraceRecorder(db_path=":memory:")
        session = recorder.create_session("Test Recording", 100)
        
        self.assertEqual(session.name, "Test Recording")
        self.assertEqual(session.sample_rate_ms, 100)
    
    def test_add_variable(self):
        from b3nb0x_plc.trace_record import TraceRecorder, TraceVariable
        
        recorder = TraceRecorder(db_path=":memory:")
        session = recorder.create_session("Test")
        
        var = TraceVariable(name="Temp", address="DB1.DBD0", data_type="REAL")
        success = recorder.add_variable(session.id, var)
        
        self.assertTrue(success)
        self.assertEqual(len(session.variables), 1)
    
    def test_recording(self):
        from b3nb0x_plc.trace_record import TraceRecorder, TraceVariable
        
        recorder = TraceRecorder(db_path=":memory:")
        session = recorder.create_session("Record Test", 50)
        
        var = TraceVariable(name="Test", address="I0.0", data_type="BOOL")
        recorder.add_variable(session.id, var)
        
        # Start recording
        success = recorder.start_recording(session.id)
        self.assertTrue(success)
        self.assertTrue(session.recording)
        
        # Simulate some values
        import time
        for i in range(10):
            recorder.update_variable(var.id, i % 2 == 0)
            time.sleep(0.01)
        
        # Stop
        recorder.stop_recording(session.id)
        self.assertFalse(session.recording)
        
        # Check data
        data = session.get_data(var.id)
        self.assertGreater(len(data), 0)
    
    def test_export(self):
        from b3nb0x_plc.trace_record import TraceRecorder, TraceVariable
        
        recorder = TraceRecorder(db_path=":memory:")
        session = recorder.create_session("Export Test")
        
        var = TraceVariable(name="TestVar", address="DB1.DBD0", data_type="REAL")
        recorder.add_variable(session.id, var)
        
        # Add some data
        import time
        session.start()
        for i in range(5):
            session.add_sample(var.id, time.time(), i * 1.5)
        session.stop()
        
        # Export CSV
        csv = recorder.export_csv(session.id)
        self.assertIn("timestamp", csv)
        self.assertIn("TestVar", csv)
        
        # Export JSON
        js = recorder.export_json(session.id)
        self.assertIn("session", js)


if __name__ == "__main__":
    unittest.main()
