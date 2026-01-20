import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer
import random
import os

# ==========================================
# 1.(Pack/Unpack)
# ==========================================


def pack_weights(weights_list, bits_per_item):
    packed_data = 0
    for i, item in enumerate(weights_list):
        mask = (1 << bits_per_item) - 1
        val_masked = item & mask
        packed_data |= val_masked << (i * bits_per_item)
    return packed_data


def unpack_result(packed_val, cols, bits_per_item=32):
    res = []
    mask = (1 << bits_per_item) - 1
    for c in range(cols):
        val = (packed_val >> (c * bits_per_item)) & mask
        res.append(val)
    return res


def load_hex_file(filename):
    data_list = []
    try:
        with open(filename, 'r') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                vals = [int(line[i:i+2], 16) for i in range(0, len(line), 2)]
                data_list.append(vals)
        return data_list
    except FileNotFoundError:
        print(
            f"Error: File {filename} not found. Please run generate_hex_local.py first.")
        exit()

# ==========================================
# 2.(Golden Model)
# ==========================================


def golden_model(input_matrix, weight_matrix):
    rows = len(input_matrix)
    cols = len(weight_matrix[0])
    depth = len(input_matrix[0])

    expected_output = [0] * cols

    for c in range(cols):
        col_sum = 0
        for r in range(rows):
            for d in range(depth):
                col_sum += input_matrix[r][d] * weight_matrix[r][c]
        expected_output[c] = col_sum
    return expected_output

# ==========================================
# 3. testbench
# ==========================================


@cocotb.test()
async def test_top_module(dut):
    ROWS = 4
    COLS = 4
    DEPTH = 64

    # Load input data from hex files
    dut._log.info("Loading simulation data from files...")

    script_dir = os.path.dirname(os.path.abspath(__file__))
    inputs_path = os.path.join(script_dir, "sim_data", "inputs.hex")
    weights_path = os.path.join(script_dir, "sim_data", "weights.hex")
    dut._log.info(f"Loading data from: {inputs_path}")
    all_inputs = load_hex_file(inputs_path)
    all_weights = load_hex_file(weights_path)
    weights_linear = all_weights[0]
    weights_matrix = [weights_linear[i*COLS: (i+1)*COLS] for i in range(ROWS)]
    image_flat = all_inputs[0]
    input_matrix = []

    for r in range(ROWS):
        row_data = []
        for t in range(DEPTH):
            if t < COLS:
                pixel_val = image_flat[r * COLS + t]
                row_data.append(pixel_val)
            else:
                row_data.append(0)
        input_matrix.append(row_data)

    # Calculate expected output using golden model
    expected_output = golden_model(input_matrix, weights_matrix)
    dut._log.info(f"Golden Model Expects: {expected_output}")

    # Initialize inputs
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    dut.wr_en.value = 0
    dut.wr_addr.value = 0
    dut.wr_data.value = 0
    dut.en_weight_load.value = 0
    dut.in_weight.value = 0
    dut.wr_row_sel.value = 0
    dut.start.value = 0

    # Reset the DUT
    dut.rst_n.value = 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    dut._log.info("Reset complete")

    # Weights loading
    dut._log.info("Weights loading...")
    dut.in_weight.value = pack_weights(weights_linear, 8)
    await RisingEdge(dut.clk)
    dut.en_weight_load.value = 1
    await RisingEdge(dut.clk)
    dut.en_weight_load.value = 0
    await RisingEdge(dut.clk)
    dut._log.info("Weights loaded.")

    # Fill input buffer
    dut._log.info("Filling input buffer...")

    for r in range(ROWS):
        dut.wr_row_sel.value = r
        for addr in range(DEPTH):
            dut.wr_en.value = 1
            dut.wr_addr.value = addr
            dut.wr_data.value = input_matrix[r][addr]
            await RisingEdge(dut.clk)

    dut.wr_en.value = 0
    dut._log.info("Input buffer filled.")

    # Start Inference
    dut._log.info("Starting inference...")
    dut.start.value = 1
    await RisingEdge(dut.clk)
    dut.start.value = 0

    # Wait for done signal
    timeout_counter = 0
    while dut.done.value == 0:
        await RisingEdge(dut.clk)
        timeout_counter += 1
        if timeout_counter > 200:
            assert False, "Timeout! Done signal never went high."

    dut._log.info(f"Done signal received at cycle {timeout_counter}!")

    # Read and verify output
    raw_res = int(dut.out_psum.value)
    rtl_output = unpack_result(raw_res, COLS, 32)

    dut._log.info(f"RTL Output:    {rtl_output}")
    dut._log.info(f"Expected:      {expected_output}")

    if rtl_output == expected_output:
        dut._log.info("Test Passed! Top module works perfectly.")
    else:
        dut._log.error("Test Failed! Mismatch.")
        assert False, "Output mismatch"
