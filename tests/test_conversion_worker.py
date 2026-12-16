import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import main


class ConversionWorkerTests(unittest.TestCase):
    def test_main_window_starts_and_builds_header(self):
        app = main.QApplication.instance() or main.QApplication([])
        window = main.MainWindow()
        self.addCleanup(window.close)
        self.assertIsNotNone(window.brand_icon)
        self.assertEqual(window.windowTitle(), f"EPS to PDF PRO {main.APP_VERSION}")

    def run_worker(self, dpi, page_mode="EPS original size", color_mode="Preserve"):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        source = Path(temp.name) / "sample.eps"
        target = Path(temp.name) / "sample.pdf"
        source.write_text("%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 100 100\nshowpage\n", encoding="ascii")
        worker = main.ConversionWorker([(5, source, target)], "fake-gs", dpi, page_mode, color_mode)
        statuses = []
        worker.file_status.connect(lambda row, state, detail: statuses.append((row, state, detail)))

        def fake_run(command, **kwargs):
            output_arg = next(arg for arg in command if arg.startswith("-sOutputFile="))
            Path(output_arg.split("=", 1)[1]).write_bytes(b"%PDF-1.7\nmock")
            return subprocess.CompletedProcess(command, 0, "", "")

        with patch.object(main.subprocess, "run", side_effect=fake_run) as run:
            worker.run()

        return statuses, run.call_args.args[0], target

    def test_original_quality_does_not_force_raster_resolution(self):
        statuses, command, target = self.run_worker("Original")
        self.assertTrue(target.exists())
        self.assertTrue(any(arg == "-dEPSCrop" for arg in command))
        self.assertFalse(any(arg.startswith("-r") for arg in command))
        self.assertEqual(statuses[0][0:2], (5, "Converting"))
        self.assertEqual(statuses[1][0:2], (5, "Completed"))

    def test_explicit_dpi_is_applied(self):
        _, command, _ = self.run_worker("300")
        self.assertIn("-r300", command)

    def test_cmyk_mode_is_applied_when_requested(self):
        _, command, _ = self.run_worker("Original", color_mode="CMYK")
        self.assertIn("-sColorConversionStrategy=CMYK", command)
        self.assertIn("-dProcessColorModel=/DeviceCMYK", command)


    def test_real_ghostscript_eps_to_pdf_conversion(self):
        gs = main.locate_ghostscript()
        if not gs:
            self.skipTest("Ghostscript is not installed")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        source = Path(temp.name) / "integration.eps"
        target = Path(temp.name) / "integration.pdf"
        source.write_text(
            "%!PS-Adobe-3.0 EPSF-3.0\n"
            "%%BoundingBox: 0 0 100 100\n"
            "newpath 10 10 moveto 90 10 lineto 90 90 lineto 10 90 lineto closepath\n"
            "0.2 0.4 0.8 setrgbcolor fill\n"
            "showpage\n",
            encoding="ascii",
        )
        worker = main.ConversionWorker([(2, source, target)], gs, "Original", "EPS original size", "Preserve")
        statuses = []
        worker.file_status.connect(lambda row, state, detail: statuses.append((row, state, detail)))
        worker.run()
        self.assertTrue(target.exists(), statuses)
        self.assertGreater(target.stat().st_size, 100)
        self.assertTrue(target.read_bytes().startswith(b"%PDF-"))
        self.assertEqual(statuses[-1][0:2], (2, "Completed"))


if __name__ == "__main__":
    unittest.main()
