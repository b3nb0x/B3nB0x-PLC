"""Tests for v1.0.0 features: SFC Editor, Deployment."""
import unittest


class TestSFCEditor(unittest.TestCase):
    """Test SFC Editor (Sequential Function Chart)."""
    
    def test_import(self):
        from b3nb0x_plc.sfc_editor import (
            SFCProgram, SFCNetwork, SFCStep, SFCTransition, SFCAction,
            SFCElementType, ActionType, SFC_LIBRARY,
            get_sfc_editor_html, handle_sfc_api
        )
        self.assertGreater(len(SFC_LIBRARY), 0)
    
    def test_sfc_program(self):
        from b3nb0x_plc.sfc_editor import SFCProgram, SFCStep, SFCTransition, SFCAction, ActionType
        
        prog = SFCProgram(name="Test SFC")
        net = prog.add_network()
        
        # Create steps
        step1 = SFCStep(name="Init", number=0, is_initial=True)
        step2 = SFCStep(name="Run", number=1)
        
        # Create transition
        trans = SFCTransition(
            name="T1",
            condition="Start",
            from_steps=[step1.id],
            to_steps=[step2.id]
        )
        
        # Add action
        action = SFCAction(name="StartMotor", type=ActionType.S, code="Q0.0 := TRUE;")
        step2.actions.append(action)
        
        net.steps = [step1, step2]
        net.transitions = [trans]
        
        self.assertEqual(len(net.steps), 2)
        self.assertEqual(len(net.transitions), 1)
    
    def test_st_export(self):
        from b3nb0x_plc.sfc_editor import SFCProgram, SFCStep, SFCTransition
        
        prog = SFCProgram(name="Export Test")
        prog.variables = {"Start": {"type": "BOOL"}, "Stop": {"type": "BOOL"}}
        
        net = prog.add_network()
        step1 = SFCStep(name="Idle", number=0, is_initial=True)
        step2 = SFCStep(name="Active", number=1)
        trans = SFCTransition(name="T1", condition="Start", from_steps=[step1.id], to_steps=[step2.id])
        
        net.steps = [step1, step2]
        net.transitions = [trans]
        
        st = prog.to_st()
        self.assertIn("PROGRAM Export_Test", st)
        self.assertIn("CASE step OF", st)
        self.assertIn("END_PROGRAM", st)
    
    def test_action_types(self):
        from b3nb0x_plc.sfc_editor import ActionType
        
        # Check all action types exist
        types = [t.value for t in ActionType]
        self.assertIn("N", types)
        self.assertIn("S", types)
        self.assertIn("R", types)
        self.assertIn("P", types)


class TestDeployment(unittest.TestCase):
    """Test Deployment System."""
    
    def test_import(self):
        from b3nb0x_plc.deployment import (
            DeploymentManager, DeploymentTarget, DeploymentJob,
            PLCMode, DeploymentStatus,
            get_deployment, handle_deployment_api
        )
        self.assertIsNotNone(DeploymentManager)
    
    def test_add_target(self):
        from b3nb0x_plc.deployment import DeploymentManager, DeploymentTarget
        
        dm = DeploymentManager()
        target = DeploymentTarget(
            name="Test PLC",
            host="192.168.1.1",
            protocol="s7",
            cpu_type="S7-1500"
        )
        dm.add_target(target)
        
        self.assertEqual(len(dm.targets), 1)
        self.assertIn(target.id, dm.targets)
    
    def test_connect_disconnect(self):
        from b3nb0x_plc.deployment import DeploymentManager, DeploymentTarget
        
        dm = DeploymentManager()
        target = DeploymentTarget(name="Test", host="127.0.0.1")
        dm.add_target(target)
        
        # Connect (simulated)
        success = dm.connect(target.id)
        self.assertTrue(success)
        self.assertTrue(target.connected)
        
        # Disconnect
        dm.disconnect(target.id)
        self.assertFalse(target.connected)
    
    def test_download_job(self):
        from b3nb0x_plc.deployment import DeploymentManager, DeploymentTarget, DeploymentStatus
        
        dm = DeploymentManager()
        target = DeploymentTarget(name="Test", host="127.0.0.1")
        dm.add_target(target)
        
        # Create download job
        job = dm.download(target.id, "/path/to/project")
        self.assertEqual(job.type, "download")
        self.assertEqual(job.target_id, target.id)
        # Job will complete asynchronously
    
    def test_upload_job(self):
        from b3nb0x_plc.deployment import DeploymentManager, DeploymentTarget
        
        dm = DeploymentManager()
        target = DeploymentTarget(name="Test", host="127.0.0.1")
        dm.add_target(target)
        
        job = dm.upload(target.id, "/path/to/project")
        self.assertEqual(job.type, "upload")
    
    def test_set_mode(self):
        from b3nb0x_plc.deployment import DeploymentManager, DeploymentTarget, PLCMode
        
        dm = DeploymentManager()
        target = DeploymentTarget(name="Test", host="127.0.0.1")
        dm.add_target(target)
        dm.connect(target.id)
        
        # Set RUN mode
        success = dm.set_mode(target.id, PLCMode.RUN)
        self.assertTrue(success)
        self.assertEqual(target.mode, PLCMode.RUN)
        
        # Set STOP mode
        success = dm.set_mode(target.id, PLCMode.STOP)
        self.assertTrue(success)
        self.assertEqual(target.mode, PLCMode.STOP)
    
    def test_status(self):
        from b3nb0x_plc.deployment import DeploymentManager, DeploymentTarget
        
        dm = DeploymentManager()
        dm.add_target(DeploymentTarget(name="T1", host="1.1.1.1"))
        dm.add_target(DeploymentTarget(name="T2", host="2.2.2.2"))
        
        status = dm.get_status()
        self.assertEqual(status["total_targets"], 2)
        self.assertEqual(status["connected"], 0)


if __name__ == "__main__":
    unittest.main()
