import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

# ==========================================
# 1.(Pack/Unpack)
# ==========================================


def pack_data(input_list, bits_per_item):
    packed_data = 0
    for i, item in enumerate(input_list):
        mask = (1 << bits_per_item) - 1
        val_masked = item & mask
        packed_data |= val_masked << (i * bits_per_item)
    return packed_data


def unpack_data(packed_data, num_items, bits_per_item):
    output_list = []
    mask = (1 << bits_per_item) - 1
    for i in range(num_items):
        item = (packed_data >> (i * bits_per_item)) & mask
        output_list.append(item)
    return output_list

# ==========================================
# 2.(Golden Model)
# ==========================================


def calc_expected_output(input_vec, weights_flat, rows, cols):
    expected = [0] * cols
    for c in range(cols):
        col_sum = 0
        for r in range(rows):
            w = weights_flat[r * cols + c]
            d = input_vec[r]
            col_sum += w * d
        expected[c] = col_sum
    return expected

# ==========================================
# 3. testbench
# ==========================================


@cocotb.test()
async def test_array(dut):
    ROWS = 4
    COLS = 4

    input_data = [1, 1, 6, 9,]
    weights = [
        1, 2, 0, 0,     # Row 0
        3, 4, 0, 5,     # Row 1
        0, 6, 0, 0,     # Row 2
        0, 8, 7, 1      # Row 3
    ]

    # Prepare input data and weights for the golden model
    expected_list = calc_expected_output(input_data, weights, ROWS, COLS)
    dut._log.info(f"Golden Model Expects: {expected_list}")

    # Initialize inputs
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    dut.in_data.value = 0
    dut.in_weight.value = 0
    dut.en_weight_load.value = 0
    dut.in_psum.value = 0

    # Reset the DUT
    dut.rst_n.value = 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    dut._log.info("Reset complete")

    # Load weights into the systolic array
    dut.in_weight.value = pack_data(weights, 8)
    dut.en_weight_load.value = 1
    await RisingEdge(dut.clk)
    dut.en_weight_load.value = 0
    dut._log.info("Weights loaded")

    # Feed input data into the systolic array
    dut._log.info("Feeding data with SKEW (Diagonal Wave)...")
    for r in range(ROWS):
        current_wave = [0] * ROWS
        current_wave[r] = input_data[r]
        dut.in_data.value = pack_data(current_wave, 8)
        await RisingEdge(dut.clk)
    dut.in_data.value = 0
    dut._log.info("Data fed completely")

    # Wait for processing to complete
    captured_results = [0] * COLS
    for i in range(15):
        await RisingEdge(dut.clk)
        raw_val = int(dut.out_psum.value)
        current_list = unpack_data(raw_val, COLS, 32)
        for col in range(COLS):
            if current_list[col] > captured_results[col]:
                captured_results[col] = current_list[col]

    # Compare results
    dut._log.info(f"RTL Result:    {captured_results}")
    dut._log.info(f"Golden Model:  {expected_list}")
    if captured_results == expected_list:
        dut._log.info("Test Passed! Perfect Match.")
    else:
        dut._log.error("Test Failed! Mismatch detected.")
        assert False, f"Expected {expected_list}, but got {captured_results}"
