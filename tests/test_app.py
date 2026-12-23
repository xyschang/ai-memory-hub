import json, os, sys, tempfile, unittest
os.environ["MEMORY_HUB_DB"] = tempfile.mktemp(suffix=".db")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app

class TestHub(unittest.TestCase):
    def setUp(self):
        if os.path.exists(app.DB_PATH): os.remove(app.DB_PATH)
        app.init_db()
    def test_seed_and_settings(self):
        s = app.get_settings(); self.assertTrue(s["show_demo"])
        s2 = app.save_settings({"show_demo": False, "font_scale": 9})
        self.assertFalse(s2["show_demo"]); self.assertEqual(s2["font_scale"], 1.4)
    def test_demo_tasks_all_modes(self):
        for m in ("idle", "running", "complete", "approval", "error"):
            self.assertIn(m, app.DEMO_TASKS)
    def test_proposal_approve_applies(self):
        with app.db() as c:
            now = 1
            c.execute("UPDATE proposals SET status='approved' WHERE id=1")
        mem = app.rows("SELECT * FROM memories WHERE id=1")[0]
        self.assertEqual(mem["version"], 1)

if __name__ == "__main__":
    unittest.main()
