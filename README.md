# Systolic Array AI Accelerator V2

![Verilog](https://img.shields.io/badge/Verilog-2005-blue.svg)
![Python](https://img.shields.io/badge/Python-3.8+-yellow.svg)
![Verification](https://img.shields.io/badge/Cocotb-Co--Simulation-green.svg)

## Project Overview

This project implements **V2** of a Weight Stationary Systolic Array AI accelerator. Based on the original V1 4x4 design, V2 keeps the core systolic-array computing model but improves the RTL structure, top-level interface, configurability, and verification coverage.

The accelerator targets matrix-vector / matrix-matrix style multiply-accumulate workloads commonly used in neural-network inference. Weights are kept stationary inside Processing Elements (PEs), while activation data is skewed through the array and partial sums are accumulated along the PE columns.

## What Improved from V1 to V2

Compared with V1, V2 introduces the following concrete improvements:

### 1. More Parameterized RTL

V1 was functionally centered around a fixed 4x4 array with hard-coded data width, psum width, buffer depth, and address width in several modules.

V2 makes the design more reusable by parameterizing key dimensions:

- `ROWS` and `COLS`: systolic array size
- `DATA_WIDTH`: activation and weight data width
- `PSUM_WIDTH`: partial-sum / result width
- `DEPTH`: input-buffer depth and active vector length capacity
- Derived `ROW_WIDTH`, `COL_WIDTH`, and `ADDR_WIDTH` through `$clog2`

This makes the RTL easier to scale and reduces hard-coded assumptions across `pe.v`, `systolic_array.v`, `input_buffer.v`, and `top_module.v`.

### 2. Updated Top-Level Interface

V1 used a simpler top-level interface:

- Packed full weight matrix input through `in_weight`
- Direct write enable/address/data signals for input buffers
- `start` / `done` control
- Packed static `out_psum` result output

V2 replaces this with a more accelerator-like transaction interface:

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

This interface is closer to real hardware IP integration style and makes the design easier to connect to bus wrappers, DMA engines, or higher-level control logic in later versions.

### 3. Runtime-Configurable Active Depth

V1 effectively ran over the full configured address range and used fixed-depth assumptions.

V2 adds `cfg_depth`, allowing each run to specify the actual number of input vectors to process. This enables shorter workloads without requiring the full buffer depth to be consumed and tested.

### 4. Improved Result Handling

V1 accumulated the final output into a packed `out_psum` bus and exposed the result as a static vector after `done`.

V2 captures array outputs into an internal `result_buffer` and then emits results through a ready/valid stream. Each output includes its matrix coordinate:

- `result_row`
- `result_col`
- `result_data`
- `result_last`

This makes output behavior clearer, easier to verify, and more scalable for multiple rows of results.

### 5. Better Flow Control

V2 introduces ready/valid handshakes for configuration, weight loading, activation loading, and result output. The result path also supports consumer-side backpressure through `result_ready`.

This is a significant step toward system-level integration, where producers and consumers may not always be able to transfer data every cycle.

### 6. More Complete Top-Level FSM

V1 mainly used `S_IDLE` and `S_RUN` states.

V2 expands top-level control into:

- `S_IDLE`: accept configuration, weights, and activations
- `S_RUN`: execute the systolic-array computation
- `S_RESULT`: stream buffered results to the outside world

This separates loading, computation, and result delivery more cleanly.

### 7. Stronger Cocotb Verification

V1 already used Cocotb and compared RTL results against a Python/PyTorch-style golden model, including MNIST-oriented demo data.

V2 improves the top-level testbench to cover more functional cases:

- Identity-like matrix case
- Signed arithmetic case
- Short active-depth case
- Random input/weight case
- Multiple depth variations, including depths 1, 2, 5, and 8
- Signed 8-bit boundary values such as `127` and `-128`
- Result-stream backpressure behavior
- Coordinate checking for `result_row` and `result_col`
- `result_last` checking
- Duplicate-result detection
- Timeout protection while waiting for result streams

V2 also keeps separate PE-level and systolic-array-level tests, making the verification structure more modular.

## System Architecture

V2 keeps the same high-level Weight Stationary systolic-array architecture as V1:

![Architecture Diagram](v2/docs/Architecture.png)

### Main RTL Blocks

- `pe.v`
  - Parameterized processing element
  - Stores one stationary weight
  - Performs signed MAC: `out_psum = in_psum + in_data * weight_reg`
  - Passes activation data horizontally

- `systolic_array.v`
  - Parameterized PE mesh
  - Connects activation and partial-sum wires between PEs
  - Packs/unpacks external data, weight, and psum buses

- `input_buffer.v`
  - Parameterized synchronous input buffer
  - Stores activation data by row and address
  - Feeds skewed activation data into the array

- `top_module.v`
  - Integrates input buffers, systolic array, control FSM, and result buffering
  - Provides ready/valid loading and result-stream interfaces
  - Supports runtime `cfg_depth`

## Repository Structure

```text
v2/
├── docs/
│   └── Architecture.png        # V2 architecture diagram
├── rtl/
│   ├── pe.v                    # Parameterized PE
│   ├── systolic_array.v        # Parameterized systolic array
│   ├── input_buffer.v          # Parameterized activation buffer
│   └── top_module.v            # V2 top-level module
├── tb/
│   ├── tb_pe.py                # PE Cocotb tests
│   ├── tb_systolic_array.py    # Array-level Cocotb tests
│   ├── tb_top.py               # Top-level Cocotb tests
│   ├── run.py                  # Python simulation launcher
│   ├── Makefile                # Cocotb Makefile flow
│   └── sim_build/              # Simulation outputs
└── readmeV2.md                 # V2 README
```

## Prerequisites

Recommended tools:

- Icarus Verilog
- Python 3.8+
- Cocotb
- cocotb-test
- GTKWave or another waveform viewer

Install Python dependencies:

```bash
pip install cocotb cocotb-test pytest
```

## How to Run V2 Simulation

From the repository root:

```bash
cd v2/tb
python run.py
```

Or from inside the `v2/` directory:

```bash
cd tb
python run.py
```

This runs the top-level Cocotb testbench `tb_top.py` with Icarus Verilog and generates waveform output in `v2/tb/sim_build/`.

You can also use the Makefile flow to select different DUT levels.

### Run PE Test

```bash
cd v2/tb
make TOPLEVEL=pe MODULE=tb_pe
```

### Run Systolic Array Test

```bash
cd v2/tb
make TOPLEVEL=systolic_array MODULE=tb_systolic_array
```

### Run Top-Level Test

```bash
cd v2/tb
make TOPLEVEL=top_module MODULE=tb_top
```

If you are already inside `v2/`, use `cd tb` instead of `cd v2/tb`.

## Verification Strategy

V2 verification uses Python golden models to compare expected MAC results against RTL simulation outputs.

The top-level test flow is:

1. Reset DUT
2. Load runtime configuration through `cfg_valid/cfg_ready`
3. Load weights one element at a time through `weight_valid/weight_ready`
4. Load activations through `act_valid/act_ready`
5. Pulse `start`
6. Collect streamed results through `result_valid/result_ready`
7. Check output values, row/column coordinates, `result_last`, and output count

Covered test categories include:

- Basic deterministic correctness
- Signed arithmetic correctness
- Variable active depth
- Randomized data
- Signed boundary values
- Output-stream backpressure

## Verification Results
**Simulation pass screenshot for `tb_top.py`**

![SimulationPass1](v2/docs/SimulationPass1.png)
![SimulationPass2](v2/docs/SimulationPass2.png)

## Current V2 Status

V2 currently demonstrates:

- Parameterized RTL structure
- 4x4 default systolic array configuration
- Weight Stationary dataflow
- Runtime-configurable active depth
- Ready/valid style load and result interfaces
- Streamed result output with row/column metadata
- Cocotb verification across PE, array, and top-module levels

## Notes

V2 should be viewed as an intermediate version between the original functional 4x4 accelerator and a more system-integrated accelerator IP. The main focus of this version is not changing the core Weight Stationary computation, but making the design more configurable, cleaner at the top-level boundary, and better verified.
