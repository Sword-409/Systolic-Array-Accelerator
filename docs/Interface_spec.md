# Top-Level Interface Specification

## 1. Overview

This document describes the top-level interface of the parameterized systolic-array accelerator.

The accelerator uses a lightweight ready/valid-style interface instead of a full AXI/APB protocol. The interface is designed to keep the RTL simple while still providing clear transaction behavior for configuration, weight loading, activation loading, computation start, and result collection.

The top-level module is:

```verilog
top_module
```

The main transaction flow is:

```text
1. Configure the active output depth.
2. Load weights.
3. Load activation data.
4. Pulse start.
5. Wait for computation latency.
6. Collect the result stream while busy is high.
7. Observe done on the final accepted result.
```

---

## 2. Parameters

The top-level design is parameterized.

| Parameter    | Description                                                                 |
| ------------ | --------------------------------------------------------------------------- |
| `ROWS`       | Number of systolic-array rows. This is also the fixed inner-product length. |
| `COLS`       | Number of systolic-array columns and output columns.                        |
| `DATA_WIDTH` | Bit width of activation and weight data.                                    |
| `PSUM_WIDTH` | Bit width of partial sums and output results.                               |
| `DEPTH`      | Maximum supported number of activation addresses / output rows.             |
| `ROW_WIDTH`  | Derived width for row indices: `$clog2(ROWS)`.                              |
| `COL_WIDTH`  | Derived width for column indices: `$clog2(COLS)`.                           |
| `ADDR_WIDTH` | Derived width for input-buffer addresses: `$clog2(DEPTH)`.                  |

The `DEPTH` parameter defines the maximum number of activation addresses that can be stored in each input buffer.
The actual number of output rows processed in one transaction is configured through `cfg_depth`.

`cfg_depth` does **not** change the inner-product length. The inner-product length is fixed by `ROWS`.

---

## 3. Data Format

Activation and weight values are interpreted by the processing elements as signed two's-complement numbers.

| Signal class | Format |
| ------------ | ------ |
| `act_data` | `DATA_WIDTH`-bit signed two's-complement activation. |
| `weight_data` | `DATA_WIDTH`-bit signed two's-complement weight. |
| `result_data` | `PSUM_WIDTH`-bit signed two's-complement result. |

For each output element, the computed function is:

```text
result[m][c] = sum_{k=0}^{ROWS-1} signed(activation_buffer[k][m]) * signed(weight[k][c])
```

where:

```text
m = output row / activation address, 0 .. cfg_depth-1
c = output column, 0 .. COLS-1
k = systolic-array row / inner-product index, 0 .. ROWS-1
```

---

## 4. Clock and Reset

| Signal  | Direction | Description       |
| ------- | --------- | ----------------- |
| `clk`   | Input     | Main clock.       |
| `rst_n` | Input     | Active-low reset. |

### Reset Behavior

When `rst_n` is low, the accelerator returns to the idle state and clears the externally visible control/status outputs.

Expected reset-visible behavior after reset is applied and the FSM is in idle:

```text
busy         = 0
done         = 0
result_valid = 0
cfg_ready    = 1
weight_ready = 1
act_ready    = 1
```

The reset logic clears the FSM state, counters, PE weight registers, and registered read data from the input buffers. The input-buffer memory array itself is not fully cleared by reset, so software/testbench should load all activation entries required for the next transaction.

After reset is released, the accelerator is ready to accept a new configuration, weights, and activation data.

---

## 5. Control Interface

| Signal  | Direction | Description                                                                |
| ------- | --------- | -------------------------------------------------------------------------- |
| `start` | Input     | Starts one computation transaction when the DUT is idle.                   |
| `busy`  | Output    | Indicates that the accelerator is running or outputting results.           |
| `done`  | Output    | One-cycle transaction-complete pulse on the final accepted result.         |

### Start Behavior

`start` should be asserted for one clock cycle after configuration, weight loading, and activation loading are complete.

A valid transaction sequence is:

```text
load cfg_depth
load weights
load activations
start = 1 for one cycle
wait for result_valid
collect result stream
observe done with the final result handshake
```

`start` is only meaningful while the DUT is idle. While `busy` is high, a new transaction should not be started.

### Busy Behavior

`busy` indicates that the accelerator is not idle.

`busy` is high during both the compute phase and the result-output phase. Therefore, result collection occurs while `busy` is still high.

### Done Behavior

`done` is asserted when the final output element of the current transaction is accepted by the downstream receiver.

In the current RTL, `done` is a combinational one-cycle pulse that occurs in the same cycle as the final result handshake:

```text
result_valid && result_ready && result_last
```

`done` is not a sticky status bit. It deasserts after the FSM returns to idle.

---

## 6. Configuration Interface

The configuration channel is used to set the number of output rows / activation addresses for the current transaction.

| Signal      | Direction | Description                                                                  |
| ----------- | --------- | ---------------------------------------------------------------------------- |
| `cfg_valid` | Input     | Indicates that `cfg_depth` is valid.                                         |
| `cfg_ready` | Output    | Indicates that the DUT can accept the configuration.                         |
| `cfg_depth` | Input     | Number of output rows / activation addresses used in the current transaction. |

`cfg_depth` has RTL width `[ADDR_WIDTH:0]`, allowing it to represent values up to `DEPTH` when `ADDR_WIDTH = $clog2(DEPTH)`.

### Configuration Handshake

The configuration is accepted when:

```text
cfg_valid && cfg_ready
```

At that clock edge, while the DUT is idle, the DUT captures `cfg_depth` into its internal `active_depth` register.

### Active Depth

`cfg_depth` controls how many activation addresses are processed and how many output rows are produced in the current transaction.

`DEPTH` is the maximum supported storage depth, while `cfg_depth` is the actual active output depth for one run.

Valid `cfg_depth` range for normal operation is:

```text
1 <= cfg_depth <= DEPTH
```

The RTL does not clamp or reject out-of-range values. Supplying `cfg_depth = 0` or `cfg_depth > DEPTH` is invalid and can cause incorrect counter behavior or out-of-range buffer access.

Example:

```text
DEPTH = 64
cfg_depth = 4
```

This means each input buffer has storage capacity for up to 64 entries, but only addresses 0 through 3 are used for this transaction. The accelerator produces 4 output rows and `4 * COLS` output elements.

---

## 7. Weight Loading Interface

The weight-loading channel writes weight values into the internal weight storage / weight bus.

| Signal         | Direction | Description                                                   |
| -------------- | --------- | ------------------------------------------------------------- |
| `weight_valid` | Input     | Indicates that the current weight data and address are valid. |
| `weight_ready` | Output    | Indicates that the DUT can accept a weight write.             |
| `weight_data`  | Input     | Signed two's-complement weight value to be loaded.            |
| `weight_row`   | Input     | Weight row / inner-product index `k`.                         |
| `weight_col`   | Input     | Weight column / output-column index `c`.                      |

### Weight Handshake

A weight value is accepted when:

```text
weight_valid && weight_ready
```

At that clock edge, the DUT writes:

```text
weight[weight_row][weight_col] = weight_data
```

### Weight Loading Rule

Weights should be loaded before asserting `start`.

The testbench loads all required `ROWS * COLS` weights before starting computation.

---

## 8. Activation Loading Interface

The activation-loading channel writes activation/input data into the internal input buffers.

| Signal      | Direction | Description                                                       |
| ----------- | --------- | ----------------------------------------------------------------- |
| `act_valid` | Input     | Indicates that the current activation data and address are valid. |
| `act_ready` | Output    | Indicates that the DUT can accept an activation write.            |
| `act_data`  | Input     | Signed two's-complement activation value to be loaded.            |
| `act_row`   | Input     | Target input-buffer row / inner-product index `k`.                |
| `act_addr`  | Input     | Address inside the selected input buffer / output row index `m`.  |

### Activation Handshake

An activation value is accepted when:

```text
act_valid && act_ready
```

At that clock edge, the DUT writes:

```text
activation_buffer[act_row][act_addr] = act_data
```

### Activation Loading Rule

Activation data should be loaded before asserting `start`.

For a normal full transaction, software/testbench should load activation addresses `0 .. cfg_depth-1` for each inner-product index `act_row = 0 .. ROWS-1`.

`act_row` and `result_row` do not describe the same dimension:

```text
act_row    = inner-product index k / selected input buffer
act_addr   = output row index m inside that input buffer
result_row = output row index m
```

---

## 9. Result Output Interface

The result channel streams output values from the accelerator.

| Signal         | Direction | Description                                                   |
| -------------- | --------- | ------------------------------------------------------------- |
| `result_valid` | Output    | Indicates that the current result output is valid.            |
| `result_ready` | Input     | Indicates that the downstream consumer can accept the result. |
| `result_data`  | Output    | Signed two's-complement output result value.                  |
| `result_row`   | Output    | Output row / activation-address index `m`.                    |
| `result_col`   | Output    | Output column index `c`.                                      |
| `result_last`  | Output    | Indicates the final result of the current transaction.        |

`result_row` is not the systolic-array row index. It is the output matrix row, corresponding to the activation address `act_addr`.

### Result Order

Results are streamed in row-major order:

```text
(result_row, result_col) =
(0, 0), (0, 1), ..., (0, COLS-1),
(1, 0), (1, 1), ..., (1, COLS-1),
...
(cfg_depth-1, 0), ..., (cfg_depth-1, COLS-1)
```

The total number of result transfers in one transaction is:

```text
cfg_depth * COLS
```

### Result Handshake

A result is accepted when:

```text
result_valid && result_ready
```

Only when both signals are high should the receiver capture:

```text
result_row
result_col
result_data
result_last
```

### Backpressure Behavior

If:

```text
result_valid = 1
result_ready = 0
```

then the current result has not yet been accepted.

The DUT holds the current output stable until `result_ready` becomes high.

The following signals remain stable under backpressure:

```text
result_data
result_row
result_col
result_last
```

This behavior is verified in the Cocotb top-level testbench.

### Last Result

`result_last` is asserted with the final output element of the current transaction.

The final output element is:

```text
result_row = cfg_depth - 1
result_col = COLS - 1
```

After the final result is accepted, `done` is asserted in that same cycle and the transaction completes.

---

## 10. Ready/Valid Handshake Rules

The design follows a simple ready/valid handshake convention.

### Input Channels

For configuration, weight, and activation channels:

```text
valid = producer has valid data
ready = DUT can accept data
valid && ready = transfer occurs
```

The producer should hold data stable while `valid = 1` and `ready = 0`.

In the current RTL, `cfg_ready`, `weight_ready`, and `act_ready` are asserted only in the idle state. Configuration, weight loading, and activation loading are therefore not accepted during computation or result output.

### Output Channel

For the result channel:

```text
result_valid = DUT has valid output
result_ready = downstream can accept output
result_valid && result_ready = result is accepted
```

The DUT holds output data stable while `result_valid = 1` and `result_ready = 0`.

---

## 11. Transaction Sequence

A typical transaction follows this sequence:

```text
1. Apply reset.
2. Wait until DUT is idle.
3. Send cfg_depth through cfg_valid/cfg_ready.
4. Load all required weights through weight_valid/weight_ready.
5. Load all required activations through act_valid/act_ready.
6. Pulse start for one cycle.
7. Wait for result_valid while busy is high.
8. Collect outputs through result_valid/result_ready.
9. Detect result_last on the final accepted output.
10. Observe done on the same cycle as the final accepted output.
11. The DUT returns to idle and busy deasserts on the next FSM update.
```

Do not wait for `busy` to deassert before collecting results. In this RTL, `busy` remains high throughout the result-output phase.

Example high-level transaction:

```text
cfg_valid  -> configure active output depth
weight_*   -> load weight matrix
act_*      -> load activation data
start      -> begin computation
result_*   -> stream output results while busy is high
done       -> one-cycle pulse with final result handshake
```

---

## 12. Testbench Interface Usage

The Cocotb top-level testbench uses helper functions to drive and monitor this interface.

| Testbench Helper                        | Interface Role                                               |
| --------------------------------------- | ------------------------------------------------------------ |
| `load_config`                           | Drives `cfg_valid`, `cfg_depth`, and waits for `cfg_ready`.  |
| `load_weights`                          | Drives the weight-loading channel.                           |
| `load_activations`                      | Drives the activation-loading channel.                       |
| `start_run`                             | Pulses `start`.                                              |
| `collect_results`                       | Monitors result output and compares with the golden model.   |
| `collect_results_with_ready_hold_check` | Verifies result stability under `result_ready` backpressure. |
| `run_case`                              | Runs a full transaction and performs scoreboard comparison.  |

The golden model used by the testbench matches the RTL interpretation:

```text
output[m][c] = sum_{k=0}^{ROWS-1} input_matrix[m][k] * weight_matrix[k][c]
```

The testbench loads `input_matrix[m][k]` as:

```text
act_row  = k
act_addr = m
act_data = input_matrix[m][k]
```

---

## 13. Verification Notes

The interface is verified using Cocotb-based tests.

Verified behaviors include:

* configuration loading through `cfg_valid/cfg_ready`,
* weight loading through `weight_valid/weight_ready`,
* activation loading through `act_valid/act_ready`,
* transaction start through `start`,
* signed output correctness using Python golden model comparison,
* result streaming through `result_valid/result_ready`,
* row-major result order and `result_last` on the final output,
* result stability when `result_ready` is low,
* reset recovery during an active transaction.

---

## 14. Known Limitations

The current interface is intentionally lightweight.

The following features are not included:

* AXI4 / AXI-Lite interface,
* APB register interface,
* register abstraction layer,
* interrupt interface,
* multi-transaction queue,
* concurrent loading during computation,
* runtime rejection/clamping of invalid `cfg_depth`,
* formal protocol verification.

These may be added in future versions if the design is extended into a more complete SoC-style IP block.

---

## 15. Summary

The top-level interface provides a simple and explicit transaction protocol for the systolic-array accelerator.

It supports:

* active output-depth configuration,
* signed weight loading,
* signed activation loading,
* computation start,
* busy/done status,
* ready/valid result streaming,
* result backpressure handling.

This interface is intentionally simpler than AXI or APB, but it is structured enough to support clear verification, waveform inspection, and future integration into a larger system.
