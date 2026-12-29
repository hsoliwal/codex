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
                    for member in ("cpu-tools.json","m3_bridge.py","m3_summary.py","m3_routes.py","m3_semantics.py"):
                        z.writestr("extension/" + member, b"fixture")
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


class QueuePackageTests(unittest.TestCase):
    """Public fixtures use the CPU contract only and no private implementation."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dist = Path(temp.name)
        self.cpu = self.dist / "m3-cpu-tools"
        self.cpu.mkdir()
        names = ("m3_bridge.py", "m3_summary.py", "m3_routes.py", "m3_semantics.py",
                 "m3_cycle.py", "m3_batch.py")
        self.payload = {name: name.encode() for name in names}
        self.payload["cpu-tools.json"] = json.dumps([
            {"id": "cpuCycle", "action": "cpu-cycle"},
            {"id": "cpuBatch", "action": "cpu-batch"}
        ]).encode()
        self.write_cpu()
        for name in receive.IDS:
            self.write_extension(name)

    def write_cpu(self):
        for name, body in self.payload.items():
            (self.cpu / name).write_bytes(body)
        files = {name: receive.sha256(self.cpu / name) for name in self.payload}
        (self.cpu / "manifest.json").write_text(json.dumps({"version": "0.4.12", "files": files}))

    def write_extension(self, name, *, omit=None, drift=None, missing_command=None, icon=None):
        ns = receive.IDS[name]
        commands = [{"command": ns + "." + row["id"]} for row in json.loads(self.payload["cpu-tools.json"])
                    if row["id"] != missing_command]
        metadata = {"name": name, "version": "0.4.12", "publisher": "synexia-labs",
                    "contributes": {"commands": commands, "viewsContainers": {
                        "activitybar": [{"id": ns + ".tools", "icon": name + ".svg"}]}}}
        with zipfile.ZipFile(self.dist / f"{name}-0.4.12.vsix", "w") as z:
            z.writestr("extension/package.json", json.dumps(metadata))
            z.writestr("extension/" + name + ".svg", icon if icon is not None else name.encode())
            for member, data in self.payload.items():
                if member != omit:
                    z.writestr("extension/" + member, b"changed" if member == drift else data)

    def test_complete_queue_profile(self):
        packages, cpu = receive.verify_packages(self.dist)
        self.assertEqual(len(packages), 2)
        self.assertEqual({p.name for p in cpu}, {"manifest.json", *self.payload})

    def test_incomplete_and_unrecognized_cpu_profiles_hold(self):
        original = self.payload.copy()
        for omit in ("m3_cycle.py", "m3_batch.py"):
            self.payload = original.copy()
            del self.payload[omit]
            self.write_cpu()
            with self.assertRaisesRegex(ValueError, "manifest"):
                receive.verify_packages(self.dist)
        self.payload = {**original, "unregistered.py": b"unsupported file"}
        self.write_cpu()
        with self.assertRaisesRegex(ValueError, "manifest"):
            receive.verify_packages(self.dist)

    def test_missing_or_changed_embedded_file_holds(self):
        for kwargs in ({"omit": "m3_cycle.py"}, {"drift": "m3_batch.py"}, {"drift": "cpu-tools.json"}):
            self.write_extension("m3-codex-local", **kwargs)
            with self.assertRaisesRegex(ValueError, "embedded CPU"):
                receive.verify_packages(self.dist)

    def test_missing_queue_command_and_shared_icon_hold(self):
        self.write_extension("m3-claude-local", missing_command="cpuBatch")
        with self.assertRaisesRegex(ValueError, "queue command"):
            receive.verify_packages(self.dist)
        self.write_extension("m3-claude-local", icon=b"m3-codex-local")
        with self.assertRaisesRegex(ValueError, "activity bar"):
            receive.verify_packages(self.dist)

    def test_wrong_registry_action_holds(self):
        self.payload["cpu-tools.json"] = self.payload["cpu-tools.json"].replace(b"cpu-cycle", b"cpu-other")
        self.write_cpu()
        for name in receive.IDS:
            self.write_extension(name)
        with self.assertRaisesRegex(ValueError, "registry"):
            receive.verify_packages(self.dist)

    def test_other_namespaced_commands_remain_compatible(self):
        registry = json.loads(self.payload["cpu-tools.json"])
        registry.append({"id": "convergeCorpus", "action": "converge-corpus"})
        self.payload["cpu-tools.json"] = json.dumps(registry).encode()
        self.write_cpu()
        for name in receive.IDS:
            self.write_extension(name)
        packages, files = receive.verify_packages(self.dist)
        self.assertEqual((len(packages), len(files)), (2, 8))

    def test_every_declared_cpu_command_is_present_in_each_client(self):
        registry = json.loads(self.payload["cpu-tools.json"])
        registry.append({"id": "convergeCorpus", "action": "converge-corpus"})
        self.payload["cpu-tools.json"] = json.dumps(registry).encode()
        self.write_cpu()
        for omitted in receive.IDS:
            for name in receive.IDS:
                self.write_extension(name, missing_command="convergeCorpus" if name == omitted else None)
            with self.subTest(omitted=omitted), self.assertRaisesRegex(ValueError, "registry command"):
                receive.verify_packages(self.dist)

    def test_duplicate_or_malformed_cpu_registry_rows_hold(self):
        registry = json.loads(self.payload["cpu-tools.json"])
        for row in ({"id": "cpuBatch", "action": "other"},
                    {"id": "third", "action": "cpu-cycle"},
                    {"id": "third", "action": "   "},
                    {"id": "invalid.name", "action": "other"},
                    {"id": ["not", "text"], "action": "other"}):
            self.payload["cpu-tools.json"] = json.dumps([*registry, row]).encode()
            self.write_cpu()
            # Receiver must reject the registry before consulting embedded files.
            with self.subTest(extra=row), self.assertRaisesRegex(ValueError, "registry"):
                receive.verify_packages(self.dist)

    def test_queue_commands_with_legacy_cpu_manifest_hold(self):
        del self.payload["m3_batch.py"], self.payload["m3_cycle.py"]
        self.write_cpu()
        with self.assertRaisesRegex(ValueError, "queue command"):
            receive.verify_packages(self.dist)
