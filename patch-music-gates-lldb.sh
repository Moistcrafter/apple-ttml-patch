#!/bin/zsh
set -euo pipefail

if ! pgrep -x Music >/dev/null; then
  open -a Music
  sleep 2
fi

script_dir="${0:A:h}"
patches="$("$script_dir/resolve-music-ttml-offsets.py" --format lldb)"

lldb \
  -o "settings set use-color false" \
  -o "process attach --name Music" \
  -o "script import lldb" \
  -o "script target = lldb.debugger.GetSelectedTarget()" \
  -o "script module = target.FindModule(lldb.SBFileSpec('Music'))" \
  -o "script header = module.GetObjectFileHeaderAddress().GetLoadAddress(target)" \
  -o "script slide = header - 0x100000000" \
  -o "script print('Music image header=%#x slide=%#x' % (header, slide))" \
  -o "script print('writing ARM64 NOP over six TTML/custom lyrics gates')" \
  -o "script patches = $patches" \
  -o "script [lldb.debugger.HandleCommand('memory write --size 1 %#x 0x1f 0x20 0x03 0xd5' % (addr + slide)) or print('patched %s at %#x' % (name, addr + slide)) for addr, name in patches]" \
  -o "script [lldb.debugger.HandleCommand('memory read --format x --size 4 --count 1 %#x' % (addr + slide)) for addr, name in patches]" \
  -o "detach" \
  -o "quit"

echo "patched Music TTML gates in memory" >&2
echo "patches reset when Music quits" >&2
