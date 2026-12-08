**English** · [简体中文](zh-CN/php-package.md)

# PHP: PicoHarness Package

Status: **draft format**, 2026-12-07. This document defines the package boundary
for a PicoHarness v2.0 application. It is not a frozen file format.

The format is called **PHP (PicoHarness Package)**, and the file extension is
**`.phpkg`**. Because "PHP" is also a programming language, the format and
document name stay "PHP" while files use `.phpkg`; using `.php` directly would
collide with PHP source files and web-server MIME handling. The CLI command name
is still open (for example `ph-pkg`).

## 1. Purpose

A PHP package is one distributable unit that contains everything needed to run an
application on a PicoHarness v2.0 board:

- the MCU-side application image or loadable module;
- the FPGA bitstream (and its identity);
- the PHEE event-engine program;
- the host protocol schema and client support;
- tests, fixtures, documentation, and build metadata;
- signatures and hashes for verification.

The package must be reproducible, versioned, hardware-aware, and loadable without
an FPGA or MCU toolchain on the user's machine.

## 2. Package layout

A package is a ZIP archive (`.phpkg`) with deterministic paths:

```text
manifest.json
mcu/
  app.bin
  app.json
fpga/
  bitstream.bin
  bitstream.json
phee/
  program.phee
  phee.json
host/
  proto/
  python/
  rust/
tests/
docs/
META-INF/
  hashes.json
  signature.ed25519
```

Rules:

- Paths are relative, normalized, and deterministic; no absolute paths, `..`, or
  symlinks.
- `manifest.json` is the canonical description. `META-INF/hashes.json` repeats the
  artifact hashes so a simple verifier can check the archive without parsing the
  full manifest.
- `META-INF/signature.ed25519` signs the canonical manifest plus the hash list.
- A package may omit `mcu/`, `fpga/`, or `phee/` only if the manifest declares
  that the corresponding artifact is already present on the device and pinned by
  hash. Self-contained packages are preferred.

## 3. Manifest

Example (illustrative, not final):

```json
{
  "format_version": 1,
  "name": "spi-flash-analyzer",
  "version": "0.1.0",
  "vendor": "example",
  "license": "MIT",
  "description": "SPI flash traffic analyzer with PHEE triggering",
  "compatibility": {
    "board_revisions": ["v2.0"],
    "mcu": {
      "family": "ch32h417",
      "variant": "CH32H417QEU6",
      "api_level": 3,
      "min_ram_kib": 256
    },
    "fpga": {
      "family": "gowin-gw5at",
      "device": "GW5AT-60",
      "package": "PG484A",
      "bitstream_id": "0123456789abcdef"
    },
    "phee": {
      "isa_version": 1,
      "min_rules": 16
    },
    "protocol": {
      "name": "picoharness.v2",
      "min_minor": 0
    }
  },
  "artifacts": [
    {
      "path": "mcu/app.bin",
      "type": "mcu-app",
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
      "size": 131072,
      "load": {"mode": "module", "entry": "app_main"}
    },
    {
      "path": "fpga/bitstream.bin",
      "type": "fpga-bitstream",
      "sha256": "1111111111111111111111111111111111111111111111111111111111111111",
      "size": 1048576,
      "bitstream_id": "0123456789abcdef"
    },
    {
      "path": "phee/program.phee",
      "type": "phee-program",
      "sha256": "2222222222222222222222222222222222222222222222222222222222222222",
      "size": 4096
    }
  ],
  "resources": {
    "fpga": {"lut": 12000, "bram_kib": 128, "dsp": 8},
    "phee": {"rules": 32, "states": 8, "counters": 4, "timers": 4, "outputs": 8},
    "streams": [
      {"id": "capture", "direction": "in", "format": "packed-8", "max_mbps": 2400}
    ]
  },
  "build": {
    "source": "https://example.invalid/picoharness-apps",
    "commit": "0000000000000000000000000000000000000000",
    "toolchains": {"mcu": "wch-gcc-...", "fpga": "gowin-eda-...", "phee": "phee-cc-1"},
    "reproducible": true
  },
  "security": {
    "signature": "ed25519",
    "key_id": "vendor-key-2026",
    "anti_rollback": 3
  }
}
```

Manifest rules:

- The `mcu`/`fpga` fields in the example use the first selection
  (CH32H417QEU6 + GW5AT-60 PG484A); they are illustrative, not a required pair.
- Unknown top-level fields are rejected unless a `format_version` rule allows
  them; unknown artifact types are rejected.
- `compatibility` is mandatory. A package must state the exact MCU family, FPGA
  family/device, PHEE ISA, and protocol range it was built for.
- `resources` is a declared budget, not a request. The device checks it against
  PHEE and FPGA capacity before loading.
- `artifacts` entries are content-addressed. The `sha256` is mandatory; the
  signature covers the manifest and the hash list.
- `load.mode` is one of `full-image`, `module`, `xip`, or `vm` (Section 5).
- `security.anti_rollback` is a monotonically increasing counter; the device
  refuses a package below its stored counter unless recovery mode is explicit.

## 4. Lifecycle

```mermaid
sequenceDiagram
    participant H as Host (phd)
    participant M as MCU
    participant F as FPGA
    H->>M: GetCapabilities
    M-->>H: MCU API, FPGA ID, PHEE capacity, current PHP
    H->>M: LoadPackage(manifest, artifact stream)
    M->>M: verify signature, hashes, compatibility, resources
    M->>F: quiesce streams and outputs
    M->>F: load bitstream if bitstream_id differs
    M->>F: load PHEE program and commit
    M->>M: install or switch MCU app image
    M-->>H: PackageReady / PackageError
    H->>M: Start(app)
    M->>F: arm PHEE and streams
    F-->>M: events and samples
    M-->>H: control responses, streams, events
```

Lifecycle rules:

- Loading is two-phase: **verify/stage** first, then **commit**. A failure before
  commit leaves the previous package running.
- The device quiesces target outputs and streams before reconfiguring the FPGA or
  swapping the MCU app. Outputs are driven to the safe state.
- If the MCU app image requires a reboot or re-enumeration, the package declares
  it; normal app switching should avoid re-enumeration where the MCU supports
  module loading.
- The host may keep packages in a content-addressed store and stream artifacts on
  demand; the device may also store packages in flash slots.
- On failure, the device returns a structured error (`INCOMPATIBLE`,
  `SIGNATURE`, `HASH`, `RESOURCE`, `LOAD`, `TIMEOUT`, `ROLLBACK`) and restores the
  previous package or the golden image.

## 5. Dynamic loading on the MCU

The MCU owns USB3, protocol handling, package management, and other CPU work.
There are four viable ways to run app-specific MCU code:

| Mode | Mechanism | Pros | Cons |
| --- | --- | --- | --- |
| `full-image` | Dual-bank firmware swap + bootloader | Simple, robust, strong isolation by reset | Reboot/re-enumeration, slower switch |
| `module` | Position-independent module + stable syscall table + MPU | Fast switch, no re-enumeration | Needs MPU, ABI discipline, linker work |
| `xip` | Execute in place from external QSPI flash with cache | Large apps, no full RAM copy | Flash latency/cache behavior, external memory |
| `vm` | Bytecode VM in the MCU runtime | Portable, sandboxed | Slower, memory overhead, not for real-time |

Recommendation:

- Start with `full-image` for the first board. It is the lowest-risk way to prove
  PHP loading, signing, rollback, and versioning.
- Add `module` or `xip` after the MCU and toolchain are selected and an MPU/ABI
  design exists.
- Do **not** use `vm` for PHEE or real-time work; PHEE is hardware. A VM may be
  useful for configuration or host-side automation only.
- On MCUs with limited internal flash (for example 960 KB), a true dual-bank
  image may not fit. Use external QSPI flash, a compressed image, or a
  single-bank bootloader with a golden recovery image.

The package format keeps the mode in the manifest so the same schema serves all
four paths.

## 6. FPGA bitstream and PHEE program

- **Bitstream identity.** `bitstream_id` is a hash of the gateware design and the
  toolchain version (Glasgow uses an 8-byte BLAKE2s digest). If the running ID
  matches, the MCU skips the download.
- **Load path.** MCU configures the FPGA over SPI/JTAG or a dedicated config
  interface. SRAM load is fast and volatile; flash load is persistent. The first
  board should support both.
- **Health check.** After configuration, the MCU reads a known register or
  bitstream magic to prove the infrastructure is alive, not just that the FPGA
  reports done.
- **PHEE program.** The host compiles the PHEE source to a versioned binary. The
  MCU validates the header, ISA version, resource budget, and CRC, then loads it
  into FPGA program memory. The program is double-buffered and committed at a
  frame/trigger boundary.
- **Readback.** PHEE counters, state, and the last N events are readable by the
  MCU for diagnostics and PHP conformance tests.
- **Partial reconfiguration** is out of scope for the first board; a full
  bitstream load with an ID check is simpler and sufficient.

## 7. Versioning

| Version | Owner | Meaning |
| --- | --- | --- |
| `format_version` | PHP | Package layout and manifest rules |
| `package_version` (manifest `version`) | Application | Semantic version of the application |
| `mcu_api_level` | MCU firmware | Incompatible host↔MCU interface changes increment it |
| `fpga_bitstream_id` | FPGA gateware | Content/toolchain identity of the bitstream |
| `phee_isa_version` | PHEE | Program encoding and semantics |
| `protocol` range | Host↔MCU | Control/stream/event schema compatibility |
| `anti_rollback` | Security | Monotonic minimum accepted package generation |

Compatibility is a conjunction: board revision, MCU family and API level, FPGA
family/device and bitstream ID, PHEE ISA, package format, and protocol range must
all match. The host refuses to load a package whose declared resources exceed the
device's discovered capacity.

## 8. Security

- **Signature.** Ed25519 over the canonical manifest and hash list. The package
  carries a `key_id`; the device has a trust store. Unsigned packages are allowed
  only in an explicit developer mode.
- **Hashes.** SHA-256 for every artifact; the verifier checks the hash list before
  parsing any binary.
- **Anti-rollback.** A monotonic counter in the manifest and in device secure
  storage. Downgrades require an explicit recovery action.
- **Isolation.** Use the MCU's MPU/secure boot if available. If not, `full-image`
  plus a bootloader and watchdog provides the isolation boundary.
- **FPGA.** Use bitstream authentication/encryption if the selected FPGA supports
  it; otherwise verify the hash in the MCU and use a challenge/response health
  check after configuration.
- **Recovery.** Keep a golden MCU image and a known-good FPGA bitstream in
  protected flash. A failed package load must not brick the board.
- **Atomic install.** Write the new slot, verify, switch the pointer, keep the old
  slot; never overwrite the running image in place.

## 9. Build and distribution

- Pin MCU, FPGA, and PHEE toolchain versions; record them in `build.toolchains`.
- Build in CI; publish the package, SBOM, and optional source archive.
- Hash and sign in a separate step; the signing key is not on the build runner.
- The host store is content-addressed (`sha256` of the package). Installation is
  offline-capable; a registry is optional.
- The file extension is fixed to `.phpkg`. The CLI name is open: `ph-pkg` is
  suggested to avoid a collision with the PHP language's `php` command.
- The package may ship host plugins (Python/Rust) generated from `host/proto/`;
  the device never executes host code.

## 10. Relation to Glasgow

| Glasgow | PHP |
| --- | --- |
| Applet class with `build`/`setup`/`run` | Manifest + MCU app + bitstream + PHEE + host client |
| Fixed FX2 firmware for all applets | App-specific MCU image/module |
| Gateware built on the host at run time | Prebuilt, signed bitstream; optional source build |
| 8-byte bitstream ID and cache | `fpga_bitstream_id` and content-addressed package store |
| Firmware API level in `bcdDevice` | `mcu_api_level` in the manifest and capability response |
| Python entry-point applets | Versioned, third-party PHP packages |
| Simulation + hardware fixtures | PHEE simulator + PHP conformance suite |

## 11. Open questions

1. CLI command name: `ph-pkg`, or something else.
2. MCU loading mode for the first board: `full-image` or `module`.
3. Device-side package store: flash slots, external QSPI, or host-resident only.
4. Signature/key model: single vendor key, per-app key, or user trust store.
5. Whether to support partial FPGA reconfiguration later.
6. Compression/encryption of package artifacts.
7. Compatibility policy for MCU API level and PHEE ISA changes.
8. How much host code may be shipped in a package and how it is sandboxed.

## 12. Sources

- [Glasgow Interface Explorer reference](glasgow-reference.md)
- [PicoHarness v2.0 mainboard](v2-mainboard.md)
- [PHEE event engine](phee.md)
- User direction, 2026-12-07; local archive under `doc/agent/raw/` (untracked).
