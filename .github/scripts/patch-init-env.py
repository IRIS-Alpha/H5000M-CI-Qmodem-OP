#!/usr/bin/env python3
"""适配 Ubuntu 26.04：保留 resolute 源，并在安装 LLVM 失败时停止初始化。"""

import pathlib
import re
import subprocess
import sys

PATH = pathlib.Path("/tmp/init_build_environment.sh")
MARKER = "[CI] Require successful LLVM installation"
NOBLE_CASE = re.compile(r'^[ \t]*"noble"\)[ \t]*\n.*?^[ \t]*;;[ \t]*$', re.M | re.S)
RESOLUTE_CASE = re.compile(r'^[ \t]*"?resolute"?(?=[ \t]*[|)])', re.M)
LLVM_INSTALL = re.compile(r'^(?P<indent>[ \t]*)apt install -y [^\n]*"clang-\$LLVM_VERSION"[^\n]*$', re.M)

if not PATH.is_file():
    sys.exit("::error::init_build_environment.sh not found")

text = PATH.read_text(encoding="utf-8")
if MARKER in text:
    sys.exit(0)

if not RESOLUTE_CASE.search(text):
    profiles = list(NOBLE_CASE.finditer(text))
    if len(profiles) != 1:
        sys.exit("::error::Cannot locate the noble toolchain profile")
    profile = profiles[0]
    resolute = profile.group().replace('"noble")', '"resolute")', 1)
    text = text[:profile.end()] + "\n" + resolute + text[profile.end():]

installs = list(LLVM_INSTALL.finditer(text))
if len(installs) != 1:
    sys.exit("::error::Cannot locate the LLVM installation in the initialization script")
install = installs[0]
indent = install.group("indent")
guard = (
    f"{indent}# {MARKER}\n"
    f"{install.group()} || {{\n"
    f'{indent}\techo "::error::LLVM $LLVM_VERSION installation failed for $VERSION_CODENAME" >&2\n'
    f"{indent}\texit 1\n"
    f"{indent}}}"
)
text = text[:install.start()] + guard + text[install.end():]

result = subprocess.run(["bash", "-n"], input=text, capture_output=True, text=True, encoding="utf-8")
if result.returncode != 0:
    print(f"::error::patched script fails bash -n: {result.stderr.strip()}", file=sys.stderr)
    sys.exit(1)

PATH.write_text(text, encoding="utf-8")
print("patch-init-env: enabled native resolute toolchain sources and LLVM install check")
