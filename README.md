# Systolic Array AI Accelerator

![Verilog](https://img.shields.io/badge/Verilog-2005-blue.svg)
![Python](https://img.shields.io/badge/Python-3.8+-yellow.svg)
![Verification](https://img.shields.io/badge/Cocotb-Co--Simulation-green.svg)
![Synthesis](https://img.shields.io/badge/Vivado-2023.2-orange.svg)

## Project Overview

This project implements a parameterized **Weight Stationary Systolic Array AI accelerator** in Verilog.

The accelerator targets matrix-vector and matrix-matrix style multiply-accumulate workloads commonly used in neural-network inference. Weights are kept stationary inside Processing Elements (PEs), while activation data is streamed through the array and partial sums are accumulated along the PE columns.

The design includes synthesizable RTL, Cocotb-based functional verification, interface documentation, functional coverage reporting, and Vivado post-synthesis timing/resource analysis.

## Key Features

### Parameterized RTL Design

The design is written with reusable parameters for the main architectural dimensions:

- `ROWS` and `COLS`: systolic-array size
- `DATA_WIDTH`: activation and weight data width
- `PSUM_WIDTH`: partial-sum and result width
- `DEPTH`: input-buffer depth and maximum active vector count
- Derived `ROW_WIDTH`, `COL_WIDTH`, and `ADDR_WIDTH` using `$clog2`

The default configuration is a 4x4 systolic array with 8-bit signed activation/weight data and 32-bit signed partial sums.

### Weight Stationary Dataflow

Each PE stores one stationary weight and performs signed multiply-accumulate computation:

```text
out_psum = in_psum + in_data * weight_reg
```

Activation data moves horizontally through the PE mesh, while partial sums accumulate through the columns. For each output element, the accelerator computes:

```text
result[m][c] = sum_{k=0}^{ROWS-1} activation[m][k] * weight[k][c]
```

### Lightweight Ready/Valid Top-Level Interface

The top-level module uses a lightweight ready/valid-style transaction interface rather than a full AXI/APB wrapper. This keeps the RTL simple while still providing clear hardware integration behavior.

The interface includes:

- Configuration channel:
  - `cfg_valid`
  - `cfg_ready`
  - `cfg_depth`
- Weight-loading channel:
  - `weight_valid`
  - `weight_ready`
  - `weight_data`
  - `weight_row`
  - `weight_col`
- Activation-loading channel:
  - `act_valid`
  - `act_ready`
  - `act_data`
  - `act_row`
  - `act_addr`
- Execution status:
  - `start`
  - `busy`
  - `done`
- Result stream channel:
  - `result_valid`
  - `result_ready`
  - `result_data`
  - `result_row`
  - `result_col`
  - `result_last`

A full signal-level description is provided in [`docs/Interface_spec.md`](docs/Interface_spec.md).

### Runtime-Configurable Active Depth

The `cfg_depth` input configures the number of activation addresses / output rows used in a transaction.

`DEPTH` defines the maximum storage capacity of each input buffer, while `cfg_depth` selects the active number of rows for the current run. This allows shorter workloads to execute without consuming the full buffer depth.

### Streamed Result Output with Backpressure

Computed results are buffered internally and emitted through a ready/valid result stream.

Each output includes its matrix coordinate:

- `result_row`
- `result_col`
- `result_data`
- `result_last`

The result stream supports consumer-side backpressure using `result_ready`. When `result_valid` is high and `result_ready` is low, the DUT holds the current result stable until it is accepted.

### Structured Functional Verification

The verification environment is based on Cocotb and Python. It verifies the design at three levels:

- PE-level signed MAC correctness
- Systolic-array-level dataflow correctness
- Top-module-level transaction, result-stream, and golden-model correctness

The top-level testbench uses Python golden models and scoreboard-style comparison. It covers directed cases, randomized cases, signed boundary values, active-depth variation, result-stream backpressure, and reset recovery.

The verification report and functional coverage plan are documented in [`docs/Verification_report.md`](docs/Verification_report.md).

### Vivado Synthesis and Timing Analysis

The RTL has been synthesized using Vivado 2023.2 for the Xilinx Artix-7 `xc7a35tcpg236-1` target.

The current post-synthesis baseline is:

| Item | Baseline |
| --- | --- |
| Tool | Vivado 2023.2 |
| Target Device | Artix-7 `xc7a35tcpg236-1` |
| Design Top | `top_module` |
| Design State | Post-Synthesis |
| Timing-Clean Clock Period | 11 ns |
| Timing-Clean Frequency | 90.909 MHz |
| LUT Utilization | 3,364 / 20,800 |
| Register Utilization | 5,855 / 41,600 |
| DSP Usage | 0 / 90 |
| BRAM Usage | 0 / 50 |

At 100 MHz, the post-synthesis timing run reports WNS = -0.915 ns, so the design is close to but does not currently close timing at 100 MHz. At an 11 ns clock period, timing is met with WNS = 0.085 ns.

The full synthesis, timing, and resource discussion is documented in [`docs/Performance_report.md`](docs/Performance_report.md), with raw Vivado reports stored in [`reports/`](reports/).

## System Architecture

![Architecture Diagram](docs/images/Architecture.png)

### Main RTL Blocks

- [`rtl/pe.v`](rtl/pe.v)
  - Parameterized processing element
  - Stores one stationary weight
  - Performs signed MAC operation
  - Passes activation data horizontally

- [`rtl/systolic_array.v`](rtl/systolic_array.v)
  - Parameterized PE mesh
  - Connects activation and partial-sum paths between PEs
  - Packs and unpacks external activation, weight, and result buses

- [`rtl/input_buffer.v`](rtl/input_buffer.v)
  - Parameterized synchronous input buffer
  - Stores activation data by row and address
  - Feeds skewed activation data into the systolic array

- [`rtl/top_module.v`](rtl/top_module.v)
  - Integrates input buffers, systolic array, control FSM, and result buffering
  - Provides ready/valid configuration, loading, and result-stream interfaces
  - Supports runtime `cfg_depth`

## Repository Structure

```text
.
├── constraints/
│   └── top_module.xdc              # Vivado clock constraint for top_module
├── docs/
│   ├── images/
│   │   ├── Architecture.png         # Architecture diagram
│   │   ├── SimulationPass1.png      # Cocotb regression screenshot
│   │   └── SimulationPass2.png      # Cocotb regression screenshot
│   ├── Interface_spec.md            # Top-level interface specification
│   ├── Performance_report.md        # Vivado synthesis/timing/resource analysis
│   └── Verification_report.md       # Verification methodology and functional coverage
├── reports/
│   ├── timing_10ns_100mhz_report.txt # Vivado timing report for 100 MHz attempt
│   ├── timing_11ns_90mhz_report.txt  # Vivado timing report for timing-clean 11 ns clock
│   └── utilization_report.txt        # Vivado post-synthesis utilization report
├── rtl/
│   ├── pe.v                         # Parameterized processing element
│   ├── systolic_array.v             # Parameterized systolic array
│   ├── input_buffer.v               # Parameterized activation buffer
│   └── top_module.v                 # Top-level accelerator module
├── tb/
│   ├── Makefile                     # Cocotb Makefile flow
│   ├── run.py                       # Python simulation launcher
│   ├── tb_pe.py                     # PE-level Cocotb tests
│   ├── tb_systolic_array.py         # Array-level Cocotb tests
│   └── tb_top.py                    # Top-level Cocotb tests
└── README.md                        # Project README
```

## Prerequisites

Recommended tools:

- Icarus Verilog
- Python 3.8+
- Cocotb
- cocotb-test
- GTKWave or another waveform viewer
- Vivado 2023.2 or compatible Vivado version for synthesis/timing analysis

Install Python dependencies:

```bash
pip install cocotb cocotb-test pytest
```

## Running Simulation

From the repository root:

```bash
cd tb
python run.py
```

This runs the top-level Cocotb testbench [`tb/tb_top.py`](tb/tb_top.py) with Icarus Verilog and generates simulation output under `tb/sim_build/`.

You can also use the Makefile flow to select different DUT levels.

### Run PE Test

```bash
cd tb
make TOPLEVEL=pe MODULE=tb_pe
```

### Run Systolic Array Test

```bash
cd tb
make TOPLEVEL=systolic_array MODULE=tb_systolic_array
```

### Run Top-Level Test

```bash
cd tb
make TOPLEVEL=top_module MODULE=tb_top
```

## Verification Strategy

The top-level verification flow is:

1. Reset DUT.
2. Load runtime configuration through `cfg_valid/cfg_ready`.
3. Load weights one element at a time through `weight_valid/weight_ready`.
4. Load activations through `act_valid/act_ready`.
5. Pulse `start`.
6. Collect streamed results through `result_valid/result_ready`.
7. Check output values, row/column coordinates, `result_last`, output count, and timeout behavior.

Covered test categories include:

- Basic deterministic correctness
- Signed arithmetic correctness
- Variable active depth
- Randomized input and weight matrices
- Signed 8-bit boundary values such as `127` and `-128`
- Zero matrix behavior
- Output-stream backpressure
- Output stability while `result_ready` is low
- Coordinate checking for `result_row` and `result_col`
- `result_last` checking
- Duplicate-result detection
- Reset recovery during an active transaction

The planned manual functional coverage points are fully covered by the current regression:

```text
Functional coverage: 18 / 18 = 100%
```

## Verification Results

Top-level Cocotb regression result:

```text
TESTS=1 PASS=1 FAIL=0 SKIP=0
```

The top-level regression includes the following scenarios:

```text
identity_like
signed
short_depth
random
depth_1
depth_2
depth_5
depth_8
signed_boundary
identity_like_backpressure
zero
result_ready_backpressure
reset_during_run
```

Simulation pass screenshots:

![SimulationPass1](docs/images/SimulationPass1.png)
![SimulationPass2](docs/images/SimulationPass2.png)

For the complete verification discussion, see [`docs/Verification_report.md`](docs/Verification_report.md).

## Vivado Constraint and Reports

The Vivado clock constraint is stored in [`constraints/top_module.xdc`](constraints/top_module.xdc):

```tcl
create_clock -period 11.000 [get_ports clk]
```

The [`reports/`](reports/) directory contains raw Vivado report outputs:

- [`reports/utilization_report.txt`](reports/utilization_report.txt): post-synthesis resource utilization
- [`reports/timing_10ns_100mhz_report.txt`](reports/timing_10ns_100mhz_report.txt): timing report for the 10 ns / 100 MHz attempt
- [`reports/timing_11ns_90mhz_report.txt`](reports/timing_11ns_90mhz_report.txt): timing report for the timing-clean 11 ns baseline

Summary timing results:

| Constraint | Frequency | WNS | TNS | Failing Endpoints | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| 10 ns | 100.000 MHz | -0.915 ns | -15.163 ns | 29 | Not Met |
| 11 ns | 90.909 MHz | 0.085 ns | 0.000 ns | 0 | Met |

## Current Status

The project currently demonstrates:

- Synthesizable parameterized Verilog RTL
- Default 4x4 Weight Stationary systolic-array accelerator
- Signed multiply-accumulate computation
- Runtime-configurable active depth
- Lightweight ready/valid load and result interfaces
- Streamed result output with row/column metadata
- Backpressure handling on the result stream
- Cocotb verification across PE, array, and top-module levels
- Python golden-model and scoreboard-based checking
- Manual functional coverage closure for the defined coverage plan
- Vivado post-synthesis utilization and timing analysis
- Timing-clean post-synthesis baseline at approximately 90.9 MHz on Artix-7

## Known Limitations and Future Work

The current project intentionally focuses on a compact, explainable accelerator RTL and verification baseline. The following items are not currently included:

- AXI4 / AXI-Lite / APB wrapper
- Interrupt or register abstraction layer
- Multi-transaction queue
- Concurrent loading during computation
- Runtime rejection or clamping of invalid `cfg_depth`
- SystemVerilog Assertions
- Tool-generated line/branch/toggle coverage
- Full SystemVerilog UVM environment
- Formal verification
- Post-implementation timing analysis
- Placement, routing, bitstream generation, and board validation
- Power estimation
- Detailed transaction-level latency and throughput measurement

Possible future work includes adding a bus wrapper, assertions, code coverage, post-implementation analysis, power estimation, higher-frequency timing optimization, and measured latency/throughput reporting.
