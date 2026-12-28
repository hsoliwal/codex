"""CPU-only receiver tests; no external checkout or model needed."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import receive


class ReceiverTests(unittest.TestCase):
    def test_revision_and_clean_tracking(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp).resolve()
            subprocess.run(["git","init","-q",str(repo)],check=True)
            (repo/"fixture").write_text("original")
            receive.git(repo,"add","fixture")
            receive.git(repo,"-c","user.name=Fixture","-c","user.email=fixture@example.invalid",
                        "commit","-qm","fixture")
            rev=receive.git(repo,"rev-parse","HEAD")
            receive.verify_checkout(repo,rev)
            for wrong in ("abc","0"*40):
                with self.assertRaises(ValueError):
                    receive.verify_checkout(repo,wrong)
            (repo/"fixture").write_text("changed")
            with self.assertRaises(ValueError):
                receive.verify_checkout(repo,rev)

    def test_archive_traversal_and_symlink_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); target=root/"snapshot"; target.mkdir()
            for name,symlink in (("../outside",False),("src/link",True),("src/./file",False)):
                def archive(*args,**kwargs):
                    with zipfile.ZipFile(root/"owner.zip","w") as z:
                        item=zipfile.ZipInfo(name)
                        if symlink:
                            item.external_attr=0o120777 << 16
                        z.writestr(item,"payload")
                with patch.object(receive.subprocess,"run",side_effect=archive):
                    with self.assertRaises(ValueError):
                        receive.materialize_snapshot(root,"a"*40,target)
            self.assertFalse((root/"outside").exists())

    def test_exact_package_and_cpu_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            dist=Path(temp)
            for name,ns in receive.IDS.items():
                with zipfile.ZipFile(dist/f"{name}-1.2.3.vsix","w") as z:
                    z.writestr("extension/package.json",json.dumps(
                        {"name":name,"version":"1.2.3","publisher":"synexia-labs",
                         "contributes":{"commands":[{"command":ns+".demo"}]}}))
            cpu=dist/"m3-cpu-tools";cpu.mkdir()
            files={}
            for name in ("cpu-tools.json","m3_bridge.py","m3_summary.py","m3_routes.py","m3_semantics.py"):
                (cpu/name).write_bytes(b"fixture")
                files[name]=receive.sha256(cpu/name)
            (cpu/"manifest.json").write_text(json.dumps({"version":"1.2.3","files":files}))
            packages, artifacts=receive.verify_packages(dist)
            self.assertEqual((len(packages),len(artifacts)),(2,6))
            (cpu/"m3_bridge.py").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"checksum"):
                receive.verify_packages(dist)
            (cpu/"m3_bridge.py").write_bytes(b"fixture")
            path=dist/"m3-codex-local-1.2.3.vsix"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("extension/package.json",json.dumps(
                    {"name":"m3-codex-local","version":"1.2.3","publisher":"openai",
                     "contributes":{"commands":[]}}))
            with self.assertRaisesRegex(ValueError,"identity"):
                receive.verify_packages(dist)
