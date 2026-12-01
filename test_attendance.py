from pathlib import Path
import importlib.util
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AttendanceTests(unittest.TestCase):
    def test_both_deployment_packages(self):
        for cloud in ("aws", "gcp"):
            with self.subTest(cloud=cloud):
                spec = importlib.util.spec_from_file_location(cloud, ROOT / cloud / "attendance.py")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                result = module.summarize((ROOT / "samples/valid.csv").read_bytes())
                self.assertEqual(result["number_of_students"], 3)
                self.assertEqual(result["average_attendance_percentage"], 78.33)
                self.assertEqual(result["students_below_75"], [
                    dict(student_id="102", name="Ravi", attendance_percentage=70.0)])
                with self.assertRaisesRegex(ValueError, "classes_attended"):
                    module.summarize((ROOT / "samples/missing-column.csv").read_bytes())
                with self.assertRaises(ValueError):
                    module.summarize(b"student_id,name,classes_held,classes_attended\n1,A,0,0")
