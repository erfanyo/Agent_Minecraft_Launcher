"""Create the optional local-AI runtime archive (llama.cpp + pinned model)."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import launcher_app.ai.model_registry as model_registry
from os_platform.system import current_os_name
from paths import runtime_llama_dir, runtime_llama_vulkan_dir
from tools import fetch_llamacpp


README = """AMCL Local AI Runtime
=====================

This archive contains llama.cpp and the pinned built-in GGUF model only.
The launcher executable is distributed separately.

Install (optional):
1. Extract this archive next to AgentMinecraftLauncher.exe, keeping the AMCL/
   folder structure.
2. Start the launcher and enable the local AI provider as usual.

Expected paths after extraction:
  AMCL/runtime/llama-cpp/
  AMCL/models/<registered model file>

Remove the AMCL/runtime and AMCL/models files to uninstall the optional pack.
"""


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _runtime_dirs():
    paths = [("AMCL/runtime/llama-cpp", runtime_llama_dir())]
    vulkan = runtime_llama_vulkan_dir()
    if os.path.isdir(vulkan) and any(
            os.path.isfile(os.path.join(vulkan, name)) for name in os.listdir(vulkan)):
        paths.append(("AMCL/runtime/llama-cpp-vulkan", vulkan))
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="Destination ZIP path")
    args = parser.parse_args()

    os_name = current_os_name()
    runtime_dir = runtime_llama_dir()
    fetch_llamacpp.verify_runtime(runtime_dir, os_name, execute=os_name == "windows")

    resource_id = "qwen3.5-0.8b-xlam-q4km"
    resource = model_registry.RESOURCES[resource_id]
    model_path = model_registry.local_path(resource_id)
    if not model_registry.is_downloaded(resource_id):
        model_registry.download(resource_id)
    actual = sha256(model_path)
    if actual != resource["sha256"]:
        raise SystemExit(f"Model SHA256 mismatch: {actual}")

    output = os.path.abspath(args.output)
    os.makedirs(os.path.dirname(output), exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as bundle:
        for prefix, directory in _runtime_dirs():
            for current, _dirs, files in os.walk(directory):
                for name in sorted(files):
                    source = os.path.join(current, name)
                    relative = os.path.relpath(source, directory).replace(os.sep, "/")
                    bundle.write(source, f"{prefix}/{relative}")
        bundle.write(model_path, f"AMCL/models/{resource['file']}")
        bundle.writestr("LOCAL_AI_README.txt", README)
    print(f"Created {output}")


if __name__ == "__main__":
    main()
