# Verification Report

## 1. Overview

This document summarizes the verification methodology and results for the parameterized systolic-array accelerator.

The goal of this verification work is to validate the functional correctness of the RTL design at multiple levels:

* Processing Element level
* Systolic Array level
* Top Module level

The verification environment is based on Cocotb and Python. It uses directed tests, randomized tests, Python golden models to check the RTL behavior.

This report focuses on functional verification and functional coverage. Tool-generated code coverage, SystemVerilog Assertions, full UVM, and post-synthesis simulation are not included in the current version.

---

## 2. Design Under Test

The design under test is a parameterized systolic-array-based accelerator using a weight-stationary dataflow.

### 2.1 Main RTL Blocks

The RTL source files are organized as:

```text
rtl/
├── input_buffer.v
├── pe.v
├── systolic_array.v
└── top_module.v
```

The main RTL modules are:

| Module             | Description                                                                                          |
| ------------------ | ---------------------------------------------------------------------------------------------------- |
| `pe.v`             | Processing Element. Stores a stationary weight and performs signed multiply-accumulate operation.    |
| `systolic_array.v` | Parameterized PE mesh. Connects activation and partial-sum paths across rows and columns.            |
| `input_buffer.v`   | Parameterized activation input buffer used by the top-level controller.                              |
| `top_module.v`     | Integrates input buffers, systolic array, control FSM, loading interfaces, and result-stream output. |

### 2.2 Top-Level Interface

The top-level module uses a lightweight ready/valid-style interface for configuration, weight loading, activation loading, and result streaming.

Main control and status signals include:

```text
clk
rst_n
start
busy
done
```

Configuration interface:

```text
cfg_valid
cfg_ready
cfg_depth
```

Weight-loading interface:

```text
weight_valid
weight_ready
weight_data
weight_row
weight_col
```

Activation-loading interface:

```text
act_valid
act_ready
act_data
act_row
act_addr
```

Result-stream interface:

```text
result_valid
result_ready
result_data
result_row
result_col
result_last
```

The `cfg_depth` signal configures the active number of input vectors for the current transaction. The design has a maximum buffer depth defined by the `DEPTH` parameter, while each run may use a shorter active depth.

---

## 3. Verification Environment

The testbench is implemented using Cocotb and Python.

The verification files are organized as:

```text
tb/
├── Makefile
├── run.py
├── tb_pe.py
├── tb_systolic_array.py
└── tb_top.py
```

The verification environment contains three levels of testing:

| Testbench              | DUT Level            | Purpose                                                                                                  |
| ---------------------- | -------------------- | -------------------------------------------------------------------------------------------------------- |
| `tb_pe.py`             | PE level             | Verifies signed multiply-accumulate behavior of one PE.                                                  |
| `tb_systolic_array.py` | Systolic array level | Verifies PE-array dataflow and column output calculation.                                                |
| `tb_top.py`            | Top module level     | Verifies ready/valid loading, active depth configuration, result streaming, and golden-model comparison. |

The top-level testbench follows a lightweight UVM-style structure using Python helper functions:

| Verification Role     | Cocotb Implementation                                                                           |
| --------------------- | ----------------------------------------------------------------------------------------------- |
| Driver-like behavior  | `load_config`, `load_weights`, `load_activations`, `start_run`                                  |
| Monitor-like behavior | `collect_results`, `collect_results_with_ready_hold_check`                                      |
| Golden model          | `golden_model`                                                                                  |
| Scoreboard comparison | `assert rtl_result == expected` inside `run_case`                                               |
| Test sequences        | Directed case functions such as `identity_like_case`, `signed_case`, and `signed_boundary_case` |

This is not a full SystemVerilog UVM environment, but it separates driving, monitoring, golden-model calculation, and checking responsibilities in a structured Cocotb testbench.

---

## 4. Golden Model and Scoreboard

The top-level golden model is implemented in Python.

For each active input vector and each output column, the golden model computes:

```text
expected[m][c] = sum(input_matrix[m][k] * weight_matrix[k][c])
```

where:

* `m` is the active vector index,
* `c` is the output column index,
* `k` iterates over the weight/input dimension.

The scoreboard compares the full RTL result stream against the Python golden result:

```text
RTL output matrix == Python golden matrix
```

The top-level result collector also checks protocol-related properties such as:

* result row index is within range,
* result column index is within range,
* duplicate results are not produced,
* `result_last` is asserted only on the final output element,
* the expected number of results is received,
* timeout protection prevents infinite waiting.

---

## 5. PE-Level Verification

The PE-level testbench verifies the basic signed multiply-accumulate behavior of one processing element.

The PE golden model is:

```text
out_psum = in_psum + in_data × in_weight
```

### 5.1 PE Test Cases

The PE testbench covers:

| Test Type              | Description                                                                |
| ---------------------- | -------------------------------------------------------------------------- |
| Basic MAC case         | Checks a simple positive multiply-accumulate operation.                    |
| Signed positive result | Checks multiplication of two negative values producing a positive product. |
| Signed negative result | Checks multiplication of positive and negative values.                     |
| Randomized PE cases    | Runs 100 randomized signed input/weight/psum combinations.                 |

The PE testbench verifies that the PE correctly loads its stationary weight and produces the expected signed partial sum.

---

## 6. Systolic-Array-Level Verification

The systolic-array-level testbench verifies the PE mesh behavior independently from the top-level controller.

It checks:

* weight packing and unpacking,
* signed activation stream input,
* weight-stationary dataflow,
* expected column output calculation,
* fixed signed stream behavior,
* randomized signed stream behavior.

### 6.1 Systolic Array Golden Model

For one input vector, the expected output for each column is calculated as:

```text
expected[c] = sum(input_vec[r] × weight[r][c])
```

The testbench then compares the extracted RTL output stream against the expected Python result.

### 6.2 Systolic Array Test Cases

| Test Case              | Description                                                         |
| ---------------------- | ------------------------------------------------------------------- |
| `fixed_signed_stream`  | Uses directed signed input vectors and fixed signed weights.        |
| `random_signed_stream` | Uses randomized signed input vectors and randomized signed weights. |

The testbench also accounts for systolic propagation latency when extracting valid results from the output trace.

---

## 7. Top-Module Verification

The top-level testbench verifies the complete accelerator behavior, including configuration, loading, execution, result streaming, and reset recovery.

### 7.1 Top-Level Test Flow

Each standard top-level test follows this sequence:

```text
1. Reset DUT.
2. Load active depth through cfg_valid / cfg_ready.
3. Load weights through weight_valid / weight_ready.
4. Load activations through act_valid / act_ready.
5. Pulse start.
6. Collect result stream through result_valid / result_ready.
7. Compare RTL result against Python golden model.
```

### 7.2 Top-Level Helper Functions

| Helper Function                         | Purpose                                                                                                  |
| --------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `reset_dut`                             | Applies reset and initializes all input/control signals.                                                 |
| `load_config`                           | Sends `cfg_depth` through the configuration channel.                                                     |
| `load_weights`                          | Loads the weight matrix into the DUT using ready/valid handshaking.                                      |
| `load_activations`                      | Loads activation data into the input buffers.                                                            |
| `start_run`                             | Starts one accelerator transaction.                                                                      |
| `collect_results`                       | Collects the result stream and checks result coordinates, duplicate outputs, `result_last`, and timeout. |
| `collect_results_with_ready_hold_check` | Checks that result outputs remain stable when `result_ready` is low.                                     |
| `run_case`                              | Runs one full standard test case and compares RTL output with the golden model.                          |
| `run_reset_during_run_case`             | Tests reset behavior during an active computation/result generation phase.                               |

---

## 8. Directed and Randomized Tests

The top-level testbench includes both directed and randomized scenarios.

### 8.1 Top-Level Test Cases

| Test Case                    | Purpose                                                                      |
| ---------------------------- | ---------------------------------------------------------------------------- |
| `identity_like`              | Verifies basic functionality using an identity-like weight matrix.           |
| `signed`                     | Verifies signed arithmetic with positive and negative values.                |
| `short_depth`                | Verifies operation with a shorter active depth.                              |
| `random`                     | Verifies randomized signed input and weight values.                          |
| `depth_1`                    | Verifies active depth = 1.                                                   |
| `depth_2`                    | Verifies active depth = 2.                                                   |
| `depth_5`                    | Verifies active depth = 5.                                                   |
| `depth_8`                    | Verifies active depth = 8.                                                   |
| `signed_boundary`            | Verifies signed 8-bit boundary values such as `127` and `-128`.              |
| `identity_like_backpressure` | Verifies normal result correctness under randomized `result_ready` behavior. |
| `zero`                       | Verifies all-zero activation and weight matrices.                            |
| `result_ready_backpressure`  | Verifies output stability when `result_ready` is held low.                   |
| `reset_during_run`           | Verifies reset recovery during an active transaction.                        |

### 8.2 Randomized Testing

Randomized testing is used at multiple levels:

* PE level: 100 randomized signed MAC cases.
* Systolic array level: randomized signed input streams and weights.
* Top module level: randomized input and weight matrices in `random_case`.

The randomized tests are used to increase confidence beyond fixed directed examples.

---

## 9. Functional Coverage Plan

Functional coverage is tracked manually through a coverage plan. Each coverage point corresponds to a meaningful design behavior or verification risk.

The current coverage plan focuses on:

* arithmetic correctness,
* signed value handling,
* active-depth variation,
* boundary values,
* result-stream protocol behavior,
* reset recovery behavior.

### 9.1 Functional Coverage Table

| Coverage Point                   | Covered By                                                    | Status  |
| -------------------------------- | ------------------------------------------------------------- | ------- |
| Basic top-level functionality    | `identity_like`                                               | Covered |
| Identity-like weight behavior    | `identity_like`                                               | Covered |
| Small positive matrix values     | `identity_like`                                               | Covered |
| Signed arithmetic                | `signed`                                                      | Covered |
| Negative value handling          | `signed`                                                      | Covered |
| Mixed signed values              | `signed`, `random`                                            | Covered |
| Random dense matrix values       | `random`                                                      | Covered |
| Short active depth               | `short_depth`                                                 | Covered |
| Active depth variation           | `depth_1`, `depth_2`, `depth_5`, `depth_8`                    | Covered |
| Signed 8-bit boundary values     | `signed_boundary`                                             | Covered |
| Zero matrix behavior             | `zero`                                                        | Covered |
| Result stream backpressure       | `identity_like_backpressure`, `result_ready_backpressure`     | Covered |
| Output stability while not ready | `result_ready_backpressure`                                   | Covered |
| Result row/column validity       | `collect_results` and `collect_results_with_ready_hold_check` | Covered |
| Duplicate result detection       | `collect_results` and `collect_results_with_ready_hold_check` | Covered |
| `result_last` correctness        | `collect_results` and `collect_results_with_ready_hold_check` | Covered |
| Reset during active transaction  | `reset_during_run`                                            | Covered |
| Reset recovery and clean re-run  | `reset_during_run`                                            | Covered |

### 9.2 Functional Coverage Result

All planned functional coverage points listed above are covered by the current top-level regression.

```text
Functional coverage: 18 / 18 = 100%
```

This is a manual functional coverage result based on the defined coverage plan and the implemented Cocotb test cases. Tool-generated code coverage is not included in the current version.

---

## 10. Regression Result

The top-level regression was executed using Icarus Verilog and Cocotb.

The final Cocotb summary shows:

```text
TESTS=1 PASS=1 FAIL=0 SKIP=0
```

The top-level regression passed all included cases in `tb_top.test_top_module_ready_valid`.

The regression log shows that the following cases passed:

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

The final top-level simulation time was 9980 ns, and the test exited with code 0.

---

## 11. Verification Summary

The current verification work demonstrates:

* PE-level signed MAC correctness,
* systolic-array-level signed stream correctness,
* top-module-level ready/valid loading and result-stream behavior,
* Python golden-model comparison,
* scoreboard-style result checking,
* active-depth configurability,
* signed boundary-value handling,
* zero matrix behavior,
* result-ready backpressure behavior,
* output stability under backpressure,
* reset recovery during an active transaction,
* manually defined functional coverage closure.

This provides a more complete verification baseline than a simple happy-path simulation.

---

## 12. Known Limitations

The current verification environment intentionally keeps the methodology lightweight and focused on Cocotb-based simulation.

The following items are not included in the current version:

* No full SystemVerilog UVM environment.
* No SystemVerilog Assertions are included.
* No tool-generated code coverage report is included.
* No toggle coverage or branch coverage report is included.
* No post-synthesis simulation is included.
* No formal verification is included.
* No power-aware verification is included.

These limitations are documented to avoid overstating the current verification scope.

---

## 13. Future Work

Future verification improvements may include:

* adding SystemVerilog Assertions for ready/valid protocol checking,
* adding assertion checks for `done` pulse behavior and output stability,
* enabling tool-generated line and branch coverage,
* adding reset-during-output testing,
* adding back-to-back transaction testing,
* increasing randomized regression seed count,
* adding post-synthesis simulation to compare synthesized netlist behavior against RTL simulation,
* adding power estimation using Vivado power analysis.

---

## 14. Conclusion

The accelerator has been verified at PE, systolic-array, and top-module levels using Cocotb.

The top-level testbench uses a Python golden model and scoreboard-style comparison to validate directed, randomized, boundary-value, active-depth, backpressure, and reset-recovery scenarios. The planned manual functional coverage points are fully covered by the current regression, and the top-level Cocotb regression passes with no failures.

This verification work provides a structured functional verification baseline for the parameterized systolic-array accelerator while keeping the methodology realistic and explainable for the current project scope.
