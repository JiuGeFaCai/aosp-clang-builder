"""Regression tests for the distribution and its command-line entry points."""
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import build


class BundleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="GKI test ")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.root = self.work / "renamed clang"
        self.bin = self.root / "bin"
        self.bin.mkdir(parents=True)
        (self.root / "libexec").mkdir()
        for name in ("bindgen", "gki-make"):
            shutil.copy2(build.SCRIPTS / name, self.bin)
        self.env = {"PATH": "/usr/bin:/bin", "LIBCLANG_PATH": "/wrong", "CLANG_PATH": "/wrong"}

    def script(self, path, contents):
        path.write_text("#!/bin/sh\nset -eu\n" + contents)
        path.chmod(0o755)

    def test_bindgen_selects_its_sibling_libclang_and_clang(self):
        self.script(self.root / "libexec/bindgen",
                    'printf "%s\\n" "$LIBCLANG_PATH" "$CLANG_PATH" "$1" "$2"\n')
        link = self.work / "user-command"
        link.symlink_to(self.bin / "bindgen")
        lines = subprocess.check_output([link, "file name.h", "--use-core"],
                                        text=True, env=self.env).splitlines()
        self.assertEqual(Path(lines[0]).resolve(), self.root / "lib")
        self.assertEqual(lines[1:], [str(self.bin / "clang"), "file name.h", "--use-core"])

    def test_gki_make_prefers_bundled_tools_and_preserves_arguments(self):
        self.script(self.bin / "make",
                    'printf "%s\\n" "$PWD" "$(command -v bindgen)" "$RUST_LIB_SRC" "$@"\n')
        lines = subprocess.check_output([self.bin / "gki-make", "O=my out", "rustavailable"],
                                        cwd=self.work, text=True, env=self.env).splitlines()
        self.assertEqual(lines[:2], [str(self.work), str(self.bin / "bindgen")])
        self.assertEqual(Path(lines[2]).resolve(), self.root / "libexec/rust/lib/rustlib/src/rust/library")
        self.assertEqual(lines[3:], ["ARCH=arm64", "LLVM=1", "LLVM_IAS=1", "RUSTC=rustc",
                                     "BINDGEN=bindgen", "O=my out", "rustavailable"])

    def test_links_must_survive_relocation(self):
        link = self.bin / "test"
        link.symlink_to("bindgen")
        build.check_layout(self.root, {})
        for bad in ("missing", self.bin / "bindgen", "../../outside"):
            with self.subTest(bad=bad), self.assertRaises(build.BuildError):
                (self.work / "outside").touch()
                link.unlink()
                link.symlink_to(bad)
                build.check_layout(self.root, {})

    def test_modern_bundle_requires_libclang(self):
        with self.assertRaisesRegex(build.BuildError, "libclang.so"):
            build.check_layout(self.root, {"bundle_format": 2})

    def test_builtins_cannot_use_system_path(self):
        self.script(self.bin / "clang", "echo /usr/lib/clang/libclang_rt.builtins.a\n")
        with self.assertRaises(build.BuildError):
            build.builtins_path(self.root)

    def test_native_backend_and_matching_library_are_configured(self):
        build.save_metadata(self.work, {"clang_revision": "r536225", "aosp_patch_level": "1"})
        args = SimpleNamespace(targets="ARM;BPF", projects="clang;lld", jobs=1,
                               cmake_args="", configure_only=True)
        with patch.object(build, "native_architecture", return_value="aarch64"), \
                patch.object(build, "run", return_value="mock\n"), \
                patch.object(build.shutil, "which", side_effect=lambda name: f"/bin/{name}"):
            build.build(args, self.work)
        info = build.load_metadata(self.work)
        self.assertIn("AArch64", info["targets"])
        self.assertIn("-DCLANG_DEFAULT_LINKER=lld", info["cmake_options"])
        components = next(o for o in info["cmake_options"] if o.startswith("-DLLVM_DISTRIBUTION_COMPONENTS="))
        self.assertTrue({"libclang", "libclang-headers"}.issubset(components.split(";")))

    def test_packaging_requires_relocation(self):
        build.save_metadata(self.work, {"verification": "passed"})
        with self.assertRaisesRegex(build.BuildError, "relocation"):
            build.package(SimpleNamespace(), self.work)


if __name__ == "__main__":
    unittest.main()
