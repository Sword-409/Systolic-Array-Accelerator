import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


ROWS = 4
COLS = 4
DATA_WIDTH = 8
PSUM_WIDTH = 32

# ==========================================
# 1.(Pack/Unpack)
# ==========================================


def pack_data(input_list, bits_per_item):
    packed_data = 0
    mask = (1 << bits_per_item) - 1

    for i, item in enumerate(input_list):
        val_masked = item & mask
        packed_data |= val_masked << (i * bits_per_item)

    return packed_data


def unpack_data(packed_data, num_items, bits_per_item, signed=False):
    output_list = []
    mask = (1 << bits_per_item) - 1

    for i in range(num_items):
        item = (packed_data >> (i * bits_per_item)) & mask

        if signed and item >= (1 << (bits_per_item - 1)):
            item -= 1 << bits_per_item

        output_list.append(item)

    return output_list

# ==========================================
# 2.(Golden Model)
# ==========================================


def calc_expected_one_vector(input_vec, weights_flat, rows, cols):
    expected = [0] * cols

    for c in range(cols):
        col_sum = 0

        for r in range(rows):
            w = weights_flat[r * cols + c]
            d = input_vec[r]
            col_sum += d * w

        expected[c] = col_sum

    return expected


def calc_expected_stream(input_vectors, weights_flat, rows, cols):
    expected_outputs = []

    for input_vec in input_vectors:
        expected_outputs.append(
            calc_expected_one_vector(input_vec, weights_flat, rows, cols)
        )

    return expected_outputs

# ==========================================
# 3.(DUT Control Helpers)
# ==========================================


async def reset_dut(dut):
    dut.rst_n.value = 0
    dut.in_data.value = 0
    dut.in_psum.value = 0
    dut.in_weight.value = 0
    dut.en_weight_load.value = 0

    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)

    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")

    dut._log.info("Reset complete")


async def load_weights(dut, weights):
    dut.in_weight.value = pack_data(weights, DATA_WIDTH)
    dut.en_weight_load.value = 1

    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")

    dut.en_weight_load.value = 0
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")

    dut._log.info("Weights loaded")

# ==========================================
# 4.(Stream Input / Output Capture)
# ==========================================


def make_skewed_wave(input_vectors, cycle):
    current_wave = [0] * ROWS
    num_vectors = len(input_vectors)

    for r in range(ROWS):
        vector_idx = cycle - r

        if 0 <= vector_idx < num_vectors:
            current_wave[r] = input_vectors[vector_idx][r]

    return current_wave


async def feed_and_capture(dut, input_vectors):
    num_vectors = len(input_vectors)
    feed_cycles = num_vectors + ROWS - 1
    total_cycles = num_vectors + ROWS + COLS + 2
    trace = []

    for cycle in range(total_cycles):
        if cycle < feed_cycles:
            current_wave = make_skewed_wave(input_vectors, cycle)
        else:
            current_wave = [0] * ROWS

        dut.in_data.value = pack_data(current_wave, DATA_WIDTH)

        await RisingEdge(dut.clk)
        await Timer(1, unit="ns")

        raw_val = int(dut.out_psum.value)
        current_output = unpack_data(
            raw_val,
            COLS,
            PSUM_WIDTH,
            signed=True,
        )

        trace.append(current_output)

    dut.in_data.value = 0

    return trace


def extract_results_from_trace(trace, num_vectors):
    results = []

    for vector_idx in range(num_vectors):
        vector_result = []

        for c in range(COLS):
            valid_cycle = vector_idx + (ROWS - 1) + c
            vector_result.append(trace[valid_cycle][c])

        results.append(vector_result)

    return results

# ==========================================
# 5.(Check Helpers)
# ==========================================


async def check_stream_case(dut, name, input_vectors, weights):
    expected = calc_expected_stream(input_vectors, weights, ROWS, COLS)

    await load_weights(dut, weights)

    trace = await feed_and_capture(dut, input_vectors)
    result = extract_results_from_trace(trace, len(input_vectors))

    dut._log.info(f"{name} expected: {expected}")
    dut._log.info(f"{name} result:   {result}")

    assert result == expected, (
        f"{name} FAILED: expected={expected}, got={result}"
    )

    dut._log.info(f"{name} passed")

# ==========================================
# 6.(Testbench)
# ==========================================


@cocotb.test()
async def test_systolic_array_all(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())

    await reset_dut(dut)

    weights = [
        1,  -2,  0,  3,
        4,   5, -1,  0,
        0,  -3,  2,  1,
        -2,  1,  4, -1,
    ]

    input_vectors = [
        [1,  2, -3,  4],
        [2, -1,  0,  3],
        [-4, 1,  2, -2],
        [0, -3,  5,  1],
    ]

    await check_stream_case(
        dut,
        name="fixed_signed_stream",
        input_vectors=input_vectors,
        weights=weights,
    )

    random.seed(0)

    random_vectors = [
        [random.randint(-8, 7) for _ in range(ROWS)]
        for _ in range(20)
    ]

    random_weights = [
        random.randint(-8, 7)
        for _ in range(ROWS * COLS)
    ]

    await check_stream_case(
        dut,
        name="random_signed_stream",
        input_vectors=random_vectors,
        weights=random_weights,
    )

    dut._log.info("All systolic_array tests PASSED!")
