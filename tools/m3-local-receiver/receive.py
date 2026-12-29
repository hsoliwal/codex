#!/usr/bin/env python3
"""Build independent local VSIX adapters from an operator-trusted pinned checkout."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

IDS = {"m3-codex-local": "synexiaM3Codex", "m3-claude-local": "synexiaM3Claude"}
SOURCE_PATHS = ("providers.json", "src", "assets", "tools/materialize.py", "tools/render_badge.py")
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_MEMBERS = 512
CORE_FILES = frozenset({"cpu-tools.json", "m3_bridge.py", "m3_summary.py", "m3_routes.py", "m3_semantics.py"})
QUEUE_FILES = CORE_FILES | {"m3_cycle.py", "m3_batch.py"}
QUEUE_COMMANDS = {"cpuCycle": "cpu-cycle", "cpuBatch": "cpu-batch"}


def git(repo, *args):
    """Execute argv only; no network and no shell."""
    return subprocess.check_output(["git", "-C", str(repo), *args],
                                   text=True, timeout=60).strip()


def verify_checkout(repo, revision):
    """The caller explicitly trusts this exact clean local Git checkout."""
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("An exact 40-digit adapter revision is required.")
    if (Path(git(repo, "rev-parse", "--show-toplevel")).resolve() != repo
            or git(repo, "rev-parse", "HEAD") != revision
            or git(repo, "status", "--porcelain")):
        raise ValueError("Adapter checkout must be a clean repository root at the supplied revision.")


def materialize_snapshot(repo, revision, target):
    """Extract just the existing packaging recipe's tracked scope into scratch."""
    archive = target.parent / "owner.zip"
    subprocess.run(["git", "-C", str(repo), "archive", "--format=zip",
                    "-o", str(archive), revision, *SOURCE_PATHS],
                   check=True, timeout=60)
    if archive.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError("Adapter archive exceeds the bounded receiver budget.")
    with zipfile.ZipFile(archive) as package:
        items = package.infolist()
        if len(items) > MAX_MEMBERS or sum(i.file_size for i in items) > MAX_ARCHIVE_BYTES:
            raise ValueError("Adapter archive exceeds the bounded receiver budget.")
        seen = set()
        for item in items:
            path = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            if (path.is_absolute() or ".." in path.parts or "\\" in item.filename
                    or not path.parts or ":" in item.filename
                    or item.filename.rstrip("/") != path.as_posix()
                    or path.as_posix() in seen or stat.S_ISLNK(mode)):
                raise ValueError("Unsafe or duplicate archive member.")
            seen.add(path.as_posix())
        package.extractall(target)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_queue_registry(path):
    """Bind required queue actions and unique typed command IDs for both clients."""
    tools = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(tools, list):
        raise ValueError("Invalid CPU queue registry.")
    by_id, actions = {}, set()
    for tool in tools:
        if not isinstance(tool, dict):
            raise ValueError("Invalid CPU queue registry.")
        identifier, action = tool.get("id"), tool.get("action")
        if (not isinstance(identifier, str) or not re.fullmatch(r"[a-z][A-Za-z0-9]*", identifier)
                or not isinstance(action, str) or not action.strip()
                or identifier in by_id or action in actions):
            raise ValueError("Invalid CPU queue registry.")
        by_id[identifier] = action
        actions.add(action)
    if any(by_id.get(key) != action for key, action in QUEUE_COMMANDS.items()):
        raise ValueError("CPU queue registry mismatch.")
    return set(by_id)


def verify_embedded_cpu(packages, files):
    """Cross-check both clients against the portable CPU pack before copying."""
    icons = set()
    for path in packages:
        with zipfile.ZipFile(path) as package:
            entries = set(package.namelist())
            if len(entries) != len(package.namelist()):
                raise ValueError("Duplicate VSIX member.")
            for name, expected in files.items():
                member = "extension/" + name
                if member not in entries or hashlib.sha256(package.read(member)).hexdigest() != expected:
                    raise ValueError("Missing or changed embedded CPU file.")
            if set(files) == CORE_FILES:
                if any("extension/" + name in entries for name in QUEUE_FILES - CORE_FILES):
                    raise ValueError("Unexpected embedded CPU queue file.")
                continue
            manifest = json.loads(package.read("extension/package.json"))
            bars = manifest["contributes"]["viewsContainers"]["activitybar"]
            if len(bars) != 1 or bars[0]["id"] != IDS[manifest["name"]] + ".tools":
                raise ValueError("Unexpected activity bar identity.")
            member = "extension/" + bars[0]["icon"]
            if member not in entries or not member.endswith(".svg"):
                raise ValueError("Missing activity bar icon.")
            icon = package.read(member)
            if not icon or icon in icons:
                raise ValueError("Missing or colliding activity bar icon.")
            icons.add(icon)


def verify_packages(dist):
    """Validate distinct installed identities, exact command namespace and CPU manifest."""
    packages = sorted(dist.glob("*.vsix"))
    if len(packages) != len(IDS):
        raise ValueError("Expected exactly two independent extension packages.")
    found, versions, commands = set(), set(), set()
    for path in packages:
        with zipfile.ZipFile(path) as package:
            if package.testzip() is not None:
                raise ValueError("Corrupt VSIX.")
            manifest = json.loads(package.read("extension/package.json"))
        name, version = manifest["name"], manifest["version"]
        if (not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)
                or name not in IDS or manifest["publisher"] != "synexia-labs"
                or name in found or path.name != f"{name}-{version}.vsix"):
            raise ValueError("Unexpected or colliding package identity.")
        found.add(name)
        versions.add(version)
        for command in manifest["contributes"]["commands"]:
            command_id = command["command"]
            if not command_id.startswith(IDS[name]+".") or command_id in commands:
                raise ValueError("Unexpected or colliding command identity.")
            commands.add(command_id)
    if found != set(IDS) or len(versions) != 1:
        raise ValueError("Adapter package identity/version mismatch.")
    cpu = dist / "m3-cpu-tools"
    manifest = json.loads((cpu/"manifest.json").read_text(encoding="utf-8"))
    expected = frozenset(manifest["files"])
    if expected not in {CORE_FILES, QUEUE_FILES} or manifest["version"] not in versions:
        raise ValueError("CPU package manifest mismatch.")
    for name, digest in manifest["files"].items():
        if sha256(cpu/name) != digest:
            raise ValueError("CPU package checksum mismatch.")
    queue_commands = {ns + "." + key for ns in IDS.values() for key in QUEUE_COMMANDS}
    required = queue_commands if expected == QUEUE_FILES else set()
    if commands & queue_commands != required:
        raise ValueError("CPU queue command set does not match the portable pack.")
    if expected == QUEUE_FILES:
        tool_ids = verify_queue_registry(cpu / "cpu-tools.json")
        required = {ns + "." + key for ns in IDS.values() for key in tool_ids}
        if not required <= commands:
            raise ValueError("Missing declared CPU registry command in a client.")
    verify_embedded_cpu(packages, manifest["files"])
    return packages, [cpu/"manifest.json", *[cpu/name for name in sorted(expected)]]


def receive(adapter, revision, output):
    """Run the original recipe in scratch and deposit verified outputs only."""
    adapter, output = Path(adapter).resolve(strict=True), Path(output).resolve()
    verify_checkout(adapter, revision)
    if output.exists() or output.is_relative_to(adapter) or not output.parent.is_dir():
        raise ValueError("Choose a new output directory outside the adapter checkout.")
    with tempfile.TemporaryDirectory(prefix="m3-receiver-") as temp:
        snapshot = Path(temp)/"snapshot"
        snapshot.mkdir()
        materialize_snapshot(adapter, revision, snapshot)
        subprocess.run([sys.executable, "-B", str(snapshot/"tools/materialize.py")],
                       cwd=snapshot, check=True, timeout=120,
                       stdin=subprocess.DEVNULL)
        packages, cpu = verify_packages(snapshot/"dist")
        verify_checkout(adapter, revision)
        output.mkdir(exist_ok=False)
        (output/"m3-cpu-tools").mkdir()
        rows = {}
        for source in [*packages, *cpu]:
            target = output/source.name if source in packages else output/"m3-cpu-tools"/source.name
            with source.open("rb") as reader, target.open("xb") as writer:
                shutil.copyfileobj(reader, writer)
            if sha256(source) != sha256(target):
                raise ValueError("Output byte verification failed.")
            rows[target.relative_to(output).as_posix()] = sha256(target)
        receipt = {"schema": "local-adapter-receiver-v1", "source_revision":revision,
                   "artifacts":rows,"candidate_only":True,"installed":False,
                   "model_invoked":False}
        with (output/"RECEIPT.json").open("x",encoding="utf-8") as stream:
            json.dump(receipt,stream,sort_keys=True,indent=2)
            stream.write("\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter-checkout",type=Path,required=True)
    parser.add_argument("--adapter-rev",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    try:
        receipt = receive(args.adapter_checkout,args.adapter_rev,args.output)
    except (ValueError,OSError,subprocess.SubprocessError,zipfile.BadZipFile,KeyError) as error:
        print("HOLD:",error,file=sys.stderr)
        return 1
    print(f"Verified {len(receipt['artifacts'])} artifacts; no installation or model invocation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
