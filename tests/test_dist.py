"""Тест сборки дистрибутива — архива для неспециалистов."""
import zipfile

from scripts.make_dist import build_dist

REQUIRED = [
    "start_windows.bat",
    "start_linux_mac.sh",
    "converter.py",
    "converter/__init__.py",
    "converter/core.py",
    "converter/parser.py",
    "converter/formatter.py",
    "converter/web.py",
    "web/index.html",
    "requirements.txt",
    "README.md",
    "PRIVACY.md",
    "LICENSE",
    "START_HERE.txt",
]


class TestBuildDist:
    def test_zip_contains_app_and_nothing_private(self, tmp_path):
        zip_path = build_dist(tmp_path)
        assert zip_path.name == "yabank-converter-0.1.0.zip"
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
        root = "yabank-converter-0.1.0/"
        assert all(n.startswith(root) for n in names)
        for required in REQUIRED:
            assert root + required in names, f"нет файла {required}"
        assert not any("tests/" in n for n in names)
        assert not any("data/" in n for n in names)
        assert not any(".git" in n for n in names)
        assert not any(n.endswith(".pdf") for n in names)

    def test_sh_launcher_keeps_executable_bit(self, tmp_path):
        zip_path = build_dist(tmp_path)
        with zipfile.ZipFile(zip_path) as zf:
            info = zf.getinfo("yabank-converter-0.1.0/start_linux_mac.sh")
        assert (info.external_attr >> 16) & 0o111  # исполняемый бит сохранён
