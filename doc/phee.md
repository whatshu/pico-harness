**English** · [简体中文](zh-CN/phee.md)

# PHEE: PicoHarness Event Engine

Status: **draft architecture**, 2026-12-07. PHEE is the real-time logic that runs
in the FPGA of a PicoHarness v2.0 board. It is not a CPU and has no soft core:
the MCU performs all CPU work and configures PHEE; the FPGA executes PHEE
deterministically.

## 1. Purpose

PHEE lets an application express real-time behaviour over pins, protocol tokens,
counters, and time without putting the host or MCU in the decision loop. Typical
uses:

- trigger a capture on a pin edge, pattern, pulse width, or protocol token;
- drive an output or a pulse when a condition occurs;
- timestamp events and record why a trigger fired;
- run a small sequence/state machine across pins and decoded protocol events;
- start or stop a stream when a condition is met.

PHEE is deliberately smaller than a general-purpose CPU. It trades generality for
bounded latency, reproducibility, and resource predictability.

## 2. Design principles

- **MCU does CPU, FPGA does time.** USB3, protocol parsing, package management,
  and host interaction stay on the MCU. PHEE never waits for the MCU to make a
  real-time decision.
- **No soft core.** No RISC-V/MicroBlaze/Nios, no instruction fetch, no cache, no
  dynamic scheduling. PHEE is a fixed RTL pipeline driven by a program image.
- **Bounded everything.** Bounded rules, states, counters, timers, event queue, and
  worst-case latency. No dynamic allocation and no unbounded loops.
- **Observable.** Every action can carry a timestamp and a reason code; counters
  and the event queue are readable by the MCU.
- **Atomic reconfiguration.** A new program is staged and committed at a declared
  boundary; it cannot glitch outputs or corrupt an active capture.

## 3. Model

### 3.1 Event sources

| Source | Examples |
| --- | --- |
| Pin level | `A == 1`, `BUS == 0x5A` |
| Pin edge | rising, falling, any edge, debounced edge |
| Counter | `count >= N`, `count == N` |
| Timer | elapsed, timeout, periodic tick |
| Protocol token | SPI byte, I²C address/ack, UART byte, SWD/JTAG transaction marker |
| External trigger | trigger-in pin, another instrument |
| Software event | MCU writes an event register |
| Stream event | start/end of capture, FIFO threshold, overflow |

Event sources produce a normalized event with a timestamp and a source ID.

### 3.2 Rules

A rule has:

- a **match condition** over event sources, counters, timers, and state;
- an optional **state machine** with a bounded number of states;
- a **priority** and an optional **one-shot / retrigger / cooldown** policy;
- an **action list**.

Rules are evaluated in parallel where resources allow, and in a fixed priority
order when multiple rules match in the same cycle. A rule may read the current
state and the event; it may transition state and fire actions.

### 3.3 Actions

| Action | Effect |
| --- | --- |
| `TRIGGER` | Capture trigger: mark sample index, timestamp, reason |
| `OUTPUT` | Drive a pin or bus to a value |
| `PULSE` | Drive a pulse with a programmed width |
| `DRIVE` / `RELEASE` | Enable/disable the TX path; `RELEASE` returns the port to Hi-Z (TX_EN via GPIO expander) |
| `TURNAROUND` | Disable the TX driver, insert a guard time, then listen or enable the new direction |
| `SEND` | Start a serializer/pattern engine from a data buffer; non-blocking |
| `SEND_WAIT` | Like `SEND`, but stalls this rule until the buffer drains |
| `WAIT_IDLE` | Wait (bounded) for the bus/pin to be idle before driving |
| `TIMESTAMP` | Record the event time |
| `COUNTER_ADD` / `COUNTER_SET` | Update a counter |
| `EMIT` | Push an event record to the MCU event queue |
| `STREAM_START` / `STREAM_STOP` | Control a capture/generator stream |
| `IRQ` | Raise an MCU interrupt |

Actions are queued in a fixed action table; an action cannot allocate memory or
wait for the host. `SEND` is deliberately non-blocking: it enqueues a response and
lets the serializer drain it while other rules continue to evaluate. `SEND_WAIT`
is for protocols where the rule must not advance until the response is complete.
A port is either input or output at a given time; `TURNAROUND` changes the driver
state with a guard time. In the selected v2 hardware each external port has
**separate TX and RX paths (two FPGA pins)**: TX drives a transmitter enabled by
an external GPIO expander, and RX remains connected through a high-Z receiver so
PHEE can monitor the real node and support active probing. For shared half-duplex
buses, TX_EN must be disabled while listening; because the expander is slow, fast
per-event turnaround needs a fast enable path (open question).

## 4. Execution pipeline

```mermaid
flowchart LR
    IO[Pin / decoder inputs] --> SYNC[Input sync + edge detect]
    SYNC --> BUS[Event bus + timestamp]
    BUS --> RULES[Rule array + state machines]
    RULES --> ACT[Action crossbar]
    ACT --> SEQ[Action sequencer / serializer]
    SEQ --> OUT[Outputs / trigger / counters / event FIFO]
    SEQ --> TS[Timestamp and reason]
```

- **Input stage:** synchronize asynchronous pins, debounce where configured,
  detect edges, and attach a timestamp.
- **Event bus:** merge pin, counter, timer, decoder, software, and stream events
  into a fixed-width event record.
- **Rule array:** evaluate match conditions and state transitions. Combinational
  rules can complete in one to two FPGA clocks; stateful rules take a bounded
  number of clocks.
- **Action crossbar:** apply actions with priority and conflict rules (for example,
  two rules driving the same output in one cycle).
- **Action sequencer / serializer:** turn `SEND` actions into timed bit/byte
  streams, handle direction turnaround, and report completion or collision.
- **Observability:** counters, last-event records, trigger reason, and overflow
  flags are readable through the MCU interface.

## 5. Program format

A PHEE program is a versioned binary with a fixed header and four sections.

```text
Header
  magic "PHEE"        4 bytes
  isa_version         u16
  header_size         u16
  rule_count          u16
  state_count         u16
  counter_count       u16
  timer_count         u16
  output_count        u16
  event_source_count  u16
  program_size        u32
  crc32c              u32
Constants
  compare values, masks, delays, pulse widths
Event source table
  source type, pin/token id, edge/polarity, debounce
Rule table
  condition bytecode offset, state id, priority, flags, action offset
Action table
  action opcode, target, value/constant, next/state
```

### 5.1 Condition bytecode

A small stack/register machine is enough. Proposed opcodes:

- `AND`, `OR`, `NOT`, `XOR`
- `LEVEL(src)`, `EDGE(src, rising/falling/any)`
- `EQ`, `NE`, `LT`, `LE`, `GT`, `GE`
- `COUNTER(id)`, `TIMER(id)`, `TOKEN(id)`, `STATE(id)`
- `CONST(value)`
- `ALWAYS`

The compiler emits a straight-line expression per rule; no loops, jumps, or
function calls. The validator rejects programs that exceed the expression depth
or resource budget.

### 5.2 Action encoding

Each action is a fixed record: opcode, target, 32-bit value/constant index, and
flags. The action table is bounded; the compiler reports the maximum number of
actions that can fire in one cycle.

### 5.3 Commit and readback

- The MCU writes the program image into a staging buffer through a register/FIFO
  window.
- A `COMMIT` register swaps the staging and active buffers at a frame or trigger
  boundary.
- The MCU can read back counters, state, trigger reason, and the last N events.
- A `CRC32C` over the image catches transfer errors before commit.

## 6. Resource model (draft)

| Resource | Draft first-board target |
| --- | --- |
| Rules | 64 |
| States | 16 |
| Counters | 8 (32-bit) |
| Timers | 8 (32-bit, 10 ns tick or sample-clock tick) |
| Outputs | 16 |
| Event sources | 32 |
| Event FIFO | 256 records |
| Condition depth | 16 operations per rule |
| Actions per rule | 8 |

These numbers are placeholders until the FPGA resource estimate exists. The first
target device is **GW5AT-60 (PG484A)**, with 59.9K LUT4, 2.1 Mb BSRAM, and 118
DSP; the PHEE budget will be checked against that device before it is frozen. The
MCU uses a resource report in the PHEE header and in `GetCapabilities` to reject
an oversized program before loading.

The PHEE block estimate includes a small serializer/action buffer. A full
64-byte response buffer adds roughly 1K LUT and 4 KiB BRAM; that is inside the
30% resource margin, but it should be measured in synthesis.

## 7. Timing model

- PHEE runs on a declared FPGA clock (for example 100 or 200 MHz). The timestamp
  counter is 64-bit and monotonic.
- A combinational rule has a fixed pipeline latency of 1–2 clocks; a stateful
  rule has a documented bound of 2–4 clocks. The exact numbers are part of the
  FPGA implementation and must be measured, not assumed.
- Event timestamps are captured at the source, not when the MCU reads the event.
- Trigger latency is measured from the pin/decoder event to the trigger marker.
  The target is ≤100 ns for the first board, with the actual value published in
  capabilities.
- No rule may depend on the MCU, the host, or a variable-length operation.

## 8. MCU interface

PHEE exposes a small register/mailbox interface to the MCU:

| Register | Direction | Purpose |
| --- | --- | --- |
| `CONTROL` | MCU → PHEE | enable, reset, commit, arm |
| `STATUS` | PHEE → MCU | running, error, overflow, program ID |
| `PROGRAM_WINDOW` | MCU → PHEE | staged program bytes |
| `COMMIT` | MCU → PHEE | swap staged/active program |
| `COUNTER[i]` | both | read/clear/set counters |
| `STATE` | PHEE → MCU | current state per rule/group |
| `EVENT_FIFO` | PHEE → MCU | timestamped event records |
| `TX_BUFFER` | MCU → PHEE | response/pattern bytes for `SEND` |
| `TX_STATUS` | PHEE → MCU | busy/done/collision/underrun |
| `TRIGGER_INFO` | PHEE → MCU | sample index, timestamp, reason |
| `IRQ` | PHEE → MCU | event/trigger/overflow interrupt |

The MCU drains the event FIFO; PHEE never blocks on it. If the FIFO fills, PHEE
sets an overflow flag and counts dropped events rather than stalling the real-time
path.

## 9. Tooling

- A host-side DSL or table format compiles to the PHEE binary. A minimal DSL could
  look like:

  ```text
  rule spi_cs_fall when edge(CS, falling) and LEVEL(SCK) == 0
      trigger(capture, pre=1024, post=4096)
      emit("spi_cs_fall")
  ```

- The compiler performs type/resource checks and emits a resource report.
- A simulator runs the same program against recorded events and produces the same
  trace as hardware; PHP conformance tests use it.
- A disassembler and a register-map document make the binary auditable.
- The PHEE source and compiled binary are both stored in the PHP package; the
  binary is what the device loads.

## 10. Examples

### 10.1 SPI chip-select trigger

```text
rule cs_fall when edge(CS, falling)
    trigger(capture, pre=1024, post=4096)
    timestamp()
```

### 10.2 UART pattern

```text
rule at_sync when token(UART, "AT") and token_next(UART, "\r")
    emit("at_command")
    trigger(capture, pre=0, post=256)
```

### 10.3 Pulse width

```text
rule long_low when LEVEL(IRQ) == 0 and timer(low_timer) > 50us
    emit("irq_stuck_low")
    pulse(LED, 10ms)
```

### 10.4 State machine

```text
state WAIT_A:
  when edge(A, rising) -> state WAIT_B, start(timer_b, 10us)
state WAIT_B:
  when LEVEL(B) == 1 and timer_b < 10us -> state FIRE
  when timer_b >= 10us -> state WAIT_A
state FIRE:
  trigger(capture, pre=512, post=512)
  state WAIT_A
```

### 10.5 Same-pin request/response

Hardware note: the example keeps the logical same-port semantics; in the selected
v2 hardware the TX and RX paths use separate FPGA pins and the RX path stays
connected. `release(DATA)` disables the TX buffer via its GPIO-expander enable
(TX_EN), returning the port to Hi-Z.

```text
rule reply when token(UART, 0xAA)
    wait_idle(DATA, timeout=10us)
    turnaround(DATA, guard=2 bit_times)
    send(UART, "OK\r\n", baud=115200)
    release(DATA)
```

The same pin is monitored for the request and driven for the response. `TURNAROUND`
disables the driver, waits the guard time, then enables the new direction; `RELEASE`
returns the pin to Hi-Z so the next request can be received. If the target drives
the pin during the response, the collision detector aborts and emits an event.

These examples are illustrative; final syntax and opcodes are open.

## 11. Safety

- Outputs default to Hi-Z/inactive on reset, power loss, watchdog, or invalid
  target voltage.
- PHEE checks a target-voltage interlock before driving an output; the MCU owns
  the actual voltage/current limits and can disable PHEE.
- Reconfiguration is atomic at a declared boundary; no output glitch and no
  corrupt trigger.
- The program is bounded and CRC-checked; a failed load leaves the previous
  program active.
- The MCU can always reset PHEE and force outputs safe, even if PHEE is wedged.
- Shared-bus direction changes use a guard time; a collision detector (readback
  through the always-connected RX path, current limit, or open-drain wired-AND)
  aborts the response if the target also drives.

## 12. Open questions

1. Final program encoding: bytecode, table-driven, or a mix.
2. Exact rule/state/counter/timer capacity for the first FPGA.
3. Whether decoder tokens are generated by PHEE or by separate decoder blocks.
4. Priority/conflict rules when multiple actions target the same output.
5. Timestamp width and tick source (1 ns vs sample clock).
6. How much event history to keep on-chip vs stream to the MCU.
7. DSL surface and whether to support a graphical rule editor.
8. Shared-port arbitration: guard time, collision detection, open-drain support
   for I²C/1-Wire, and TX_EN timing (GPIO expander vs fast FPGA enable).
9. Event-to-output latency budget for the target protocols (UART/SPI/I²C).
10. Formal verification/coverage targets for the rule engine.

## 13. Sources

- [PicoHarness v2.0 mainboard](v2-mainboard.md)
- [PHP package format](php-package.md)
- [Glasgow reference](glasgow-reference.md)
- User direction, 2026-12-07; local archive under `doc/agent/raw/` (untracked).
