# Apple TTML Patch

Apple TTML Patch is a small macOS research tool for previewing Apple-style
Timed Text Markup Language (TTML) in the native Music app by using the local
**custom lyrics** field as the transport.

When Music normally reads custom lyrics that happen to contain TTML/XML, it strips
that payload down to plain text. This project patches a few in-memory branch
checks in the running Music process so that valid TTML stored in the custom
lyrics field can reach Music's existing native synced-lyrics renderer.

This may interest lyrics enthusiasts, archivists, and tool authors trying to
preserve or author custom timed lyrics for personal libraries, or creators trying to preview during an authoring process.

![Custom TTML shown as plain custom lyrics before patching](./images/plain.png)
![Custom TTML rendered as synchronized lyrics after patching](./images/sync.png)

## What This Is

- A local custom-lyrics preview aid for macOS Music.app.
- A reverse-engineering study of Music's local TTML parsing path.
- A way to validate whether Apple-style TTML renders correctly in the native UI.
- A companion workflow for TTML authoring tools such as [AMLL TTML Tool](https://tool.amll.dev/).

## What This Is Not

- It does not download, decrypt, expose, or redistribute Apple Music catalog lyrics.
- It does not grant Apple Music subscription features or access to server-side content.
- It does not modify music files, DRM, purchases, streams, or Apple accounts.
- It does not persistently patch Music on disk. All patches are in memory and reset when Music quits.
- It is not a stable public API. Apple can change the private implementation at any time.

## Policy / Legal Note

This repository is published as an interoperability and preservation-oriented
research project for local custom lyrics. It is intended for personal libraries,
creator workflows, and TTML debugging.

You are responsible for complying with Apple's terms, local law, workplace or
school device policies, and copyright restrictions. Do not use this to access,
copy, redistribute, or impersonate catalog content you do not have rights to use.

If you publish a fork, avoid shipping commercial lyric payloads or screenshots
that expose full commercial lyrics unless you have the rights to distribute them.
Use short self-authored TTML instead.

## Requirements

- macOS with `/System/Applications/Music.app`.
- Apple Silicon Mac. The current patch writes ARM64 instructions.
- SIP disabled for debugger attach / task memory writes. See how to disable SIP [here](https://developer.apple.com/documentation/security/disabling-and-enabling-system-integrity-protection)
- LLDB and `otool`, normally installed with Xcode Command Line Tools.
- Python 3 for the offset resolver.

Tested on macOS 26.4. Other versions may need updated signatures.

Managed Macs or SIP-enabled Macs are intentionally out of scope for native Music
patching. Those machines generally cannot attach to or modify Apple's platform
binary processes without private Apple entitlements. For those environments, use
a separate standalone TTML previewer instead of patching Music.

## Quick Start

1. Open Music.
2. Right-click a song and choose **Get Info**.
3. Open the **Lyrics** tab.
4. Paste valid Apple-style TTML into the custom lyrics field.
5. Save the track metadata.
6. Run the patcher:

```sh
./patch-music-gates-lldb.sh
```

7. Play or reload the song in Music.

If the TTML is accepted, Music should show its native synchronized lyrics view
instead of the raw custom lyrics text.

If there was an error loading lyrics, your lyrics are likely malformed or invalid.

## How It Works

Music already contains code paths that can parse TTML using Apple's internal
lyrics renderer. The custom lyrics path is gated by several local checks, such as:

- whether lyrics are considered available,
- whether the lyrics source is the expected kind,
- internal-content checks,
- the hidden `useSyncedTTML` default,
- a custom-lyrics TTML prefix check.

The patcher:

1. disassembles the installed Music binary with `otool`,
2. finds the relevant branch instructions using nearby stable anchors,
3. attaches LLDB to the running Music process,
4. computes the current ASLR slide,
5. writes ARM64 NOP instructions over the branch gates,
6. verifies the readback,
7. detaches immediately.

No breakpoints are left installed. The patch is temporary and only affects the
currently running Music process.

## Files

- [`patch-music-gates-lldb.sh`](./patch-music-gates-lldb.sh): one-shot patcher.
- [`resolve-music-ttml-offsets.py`](./resolve-music-ttml-offsets.py): resolves the branch offsets for the installed Music binary.
- [`images/plain.png`](./images/plain.png): custom lyrics before patching.
- [`images/sync.png`](./images/sync.png): native synchronized lyrics after patching.

## Inspect Resolved Offsets

To see what will be patched without attaching to Music:

```sh
./resolve-music-ttml-offsets.py --format text
```

Example output shape:

```text
0x100129ed4  lyrics availability branch: tbz w0, #0x0, ...
0x1001eb150  custom lyrics kind branch: b.ne ...
...
```

If the resolver cannot find exactly one match for each anchor, it exits before
LLDB attaches. That is intentional; it is safer to fail closed when Music's code
shape changes.

## TTML Notes

For best results, TTML should:

- begin directly with `<tt `, not an XML declaration,
- include Apple/iTunes lyric metadata where expected,
- use valid timing attributes,
- be well-formed XML,
- be pasted into the song's custom lyrics field exactly as TTML.

A typical root element includes metadata like:

```xml
<tt xmlns="http://www.w3.org/ns/ttml"
    xmlns:itunes="http://music.apple.com/lyric-ttml-internal"
    xml:lang="en-US"
    itunes:timing="Word">
```

If Music still shows plaintext after patching, first validate that the custom
lyrics field really contains TTML and that the payload starts with `<tt `.

## Troubleshooting

**`process attach` fails**

SIP is probably enabled, or the terminal/LLDB lacks permission to attach. This
workflow requires a machine where attaching to Music is allowed.

**Music still shows plain lyrics**

Quit and reopen Music, run the patcher again, then reload the track. Also confirm
that the TTML payload is still in the custom lyrics field and starts with `<tt `.

**Resolver fails after a macOS update**

Apple changed Music's code shape. Run:

```sh
./resolve-music-ttml-offsets.py --format text
```

and inspect which anchor failed. The resolver should be updated before attempting
new memory writes.

**Music crashes or behaves oddly**

Quit Music. The in-memory patch is gone after process exit. Reopen Music without
running the patcher to return to stock behavior.


## Related Tools

- [AMLL TTML Tool](https://tool.amll.dev/) for authoring and editing TTML.
- Apple's TTML documentation in the [Apple Video and Audio Asset Guide](https://help.apple.com/itc/videoaudioassetguide/#/itc0f14fecdd).

## License

GPL-3.0. See [`LICENSE`](./LICENSE).
