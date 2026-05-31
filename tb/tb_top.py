import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
import random

# ==========================================
# 1.(Signed/Unsigned Convert)
# ==========================================


def to_unsigned(value, bits):
    return value & ((1 << bits) - 1)


def to_signed(value, bits):
    value = int(value)
    if value >= (1 << (bits - 1)):
        return value - (1 << bits)
    return value

# ==========================================
# 2.(Golden Model)
# ==========================================


def golden_model(input_matrix, weight_matrix, active_depth):
    rows = active_depth
    inner_dim = len(weight_matrix)
    cols = len(weight_matrix[0])

    expected = [[0 for _ in range(cols)] for _ in range(rows)]

    for m in range(rows):
        for c in range(cols):
            acc = 0
            for k in range(inner_dim):
                acc += input_matrix[m][k] * weight_matrix[k][c]
            expected[m][c] = acc

    return expected

# ==========================================
# 3.(Ready/Valid Drivers)
# ==========================================


async def reset_dut(dut):
    dut.cfg_valid.value = 0
    dut.cfg_depth.value = 0
    dut.start.value = 0

    dut.weight_valid.value = 0
    dut.weight_data.value = 0
    dut.weight_row.value = 0
    dut.weight_col.value = 0

    dut.act_valid.value = 0
    dut.act_data.value = 0
    dut.act_row.value = 0
    dut.act_addr.value = 0

    dut.result_ready.value = 0

    dut.rst_n.value = 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)


async def load_config(dut, active_depth):
    dut.cfg_depth.value = active_depth
    dut.cfg_valid.value = 1

    while int(dut.cfg_ready.value) == 0:
        await RisingEdge(dut.clk)

    await RisingEdge(dut.clk)
    dut.cfg_valid.value = 0


async def load_weights(dut, weight_matrix, data_width):
    rows = len(weight_matrix)
    cols = len(weight_matrix[0])

    for r in range(rows):
        for c in range(cols):
            dut.weight_row.value = r
            dut.weight_col.value = c
            dut.weight_data.value = to_unsigned(
                weight_matrix[r][c], data_width)
            dut.weight_valid.value = 1

            while int(dut.weight_ready.value) == 0:
                await RisingEdge(dut.clk)

            await RisingEdge(dut.clk)

    dut.weight_valid.value = 0
    dut.weight_data.value = 0
    dut.weight_row.value = 0
    dut.weight_col.value = 0
    await RisingEdge(dut.clk)


async def load_activations(dut, input_matrix, active_depth, data_width):
    inner_dim = len(input_matrix[0])

    for m in range(active_depth):
        for k in range(inner_dim):
            dut.act_row.value = k
            dut.act_addr.value = m
            dut.act_data.value = to_unsigned(input_matrix[m][k], data_width)
            dut.act_valid.value = 1

            while int(dut.act_ready.value) == 0:
                await RisingEdge(dut.clk)

            await RisingEdge(dut.clk)

    dut.act_valid.value = 0
    dut.act_data.value = 0
    dut.act_row.value = 0
    dut.act_addr.value = 0
    await RisingEdge(dut.clk)


async def start_run(dut):
    dut.start.value = 1
    await RisingEdge(dut.clk)
    dut.start.value = 0

# ==========================================
# 4.(Result Collectors)
# ==========================================


async def collect_results(dut, active_depth, cols, psum_width, backpressure=False):
    result = [[None for _ in range(cols)] for _ in range(active_depth)]
    count = 0
    timeout = 0

    dut.result_ready.value = 1

    while True:
        if backpressure:
            dut.result_ready.value = random.choice([0, 1, 1, 1])

        await RisingEdge(dut.clk)
        timeout += 1
        assert timeout < 2000, "Timeout while waiting for result stream"

        if int(dut.result_valid.value) == 1 and int(dut.result_ready.value) == 1:
            row = int(dut.result_row.value)
            col = int(dut.result_col.value)
            data = to_signed(int(dut.result_data.value), psum_width)
            last = int(dut.result_last.value)

            assert row < active_depth, f"Invalid result_row: {row}"
            assert col < cols, f"Invalid result_col: {col}"
            assert result[row][col] is None, f"Duplicate result at row={row}, col={col}"

            result[row][col] = data
            count += 1

            if count == active_depth * cols:
                assert last == 1, "result_last was not high on final result"
                break
            else:
                assert last == 0, "result_last was high before final result"

    dut.result_ready.value = 0
    assert count == active_depth * cols, "Wrong number of output results"
    return result


async def collect_results_with_ready_hold_check(
    dut,
    active_depth,
    cols,
    psum_width,
    hold_cycles=3,
):
    result = [[None for _ in range(cols)] for _ in range(active_depth)]
    count = 0
    timeout = 0
    total = active_depth * cols

    dut.result_ready.value = 0

    while count < total:
        while int(dut.result_valid.value) == 0:
            await RisingEdge(dut.clk)
            timeout += 1
            assert timeout < 2000, "Timeout while waiting for result_valid under backpressure"

        held_row = int(dut.result_row.value)
        held_col = int(dut.result_col.value)
        held_data = int(dut.result_data.value)
        held_last = int(dut.result_last.value)

        for _ in range(hold_cycles):
            await RisingEdge(dut.clk)
            timeout += 1
            assert timeout < 2000, "Timeout during result hold check"

            assert int(
                dut.result_valid.value) == 1, "result_valid dropped while result_ready was 0"
            assert int(
                dut.result_row.value) == held_row, "result_row changed while result_ready was 0"
            assert int(
                dut.result_col.value) == held_col, "result_col changed while result_ready was 0"
            assert int(
                dut.result_data.value) == held_data, "result_data changed while result_ready was 0"
            assert int(
                dut.result_last.value) == held_last, "result_last changed while result_ready was 0"

        row = held_row
        col = held_col
        data = to_signed(held_data, psum_width)
        last = held_last

        assert row < active_depth, f"Invalid result_row: {row}"
        assert col < cols, f"Invalid result_col: {col}"
        assert result[row][col] is None, f"Duplicate result at row={row}, col={col}"

        result[row][col] = data
        count += 1

        if count == total:
            assert last == 1, "result_last was not high on final result"
        else:
            assert last == 0, "result_last was high before final result"

        dut.result_ready.value = 1
        await RisingEdge(dut.clk)
        timeout += 1
        assert timeout < 2000, "Timeout while accepting held result"

        dut.result_ready.value = 0

        # After a successful handshake, the DUT is allowed to advance
        # to the next result. Wait one cycle with ready low before
        # starting the next hold check.
        if count < total:
            await RisingEdge(dut.clk)
            timeout += 1
            assert timeout < 2000, "Timeout while waiting for next result after handshake"

    dut.result_ready.value = 0
    assert count == total, "Wrong number of output results"
    return result

# ==========================================
# 5.(Test Case Runner)
# ==========================================


async def run_case(dut, case_name, input_matrix, weight_matrix, active_depth,
                   data_width=8, psum_width=32, backpressure=False, result_hold_check=False):
    rows = len(input_matrix)
    cols = len(weight_matrix[0])

    dut._log.info(f"Running case: {case_name}")
    expected = golden_model(input_matrix, weight_matrix, active_depth)

    await reset_dut(dut)
    await load_config(dut, active_depth)
    await load_weights(dut, weight_matrix, data_width)
    await load_activations(dut, input_matrix, active_depth, data_width)
    await start_run(dut)

    if result_hold_check:
        rtl_result = await collect_results_with_ready_hold_check(
            dut,
            active_depth=active_depth,
            cols=cols,
            psum_width=psum_width,
        )
    else:
        rtl_result = await collect_results(
            dut,
            active_depth=active_depth,
            cols=cols,
            psum_width=psum_width,
            backpressure=backpressure,
        )

    dut._log.info(f"Expected: {expected}")
    dut._log.info(f"RTL:      {rtl_result}")

    assert rtl_result == expected, f"{case_name} output mismatch"
    dut._log.info(f"Case passed: {case_name}")


async def run_reset_during_run_case(dut, case_name, input_matrix, weight_matrix,
                                    active_depth, data_width=8, psum_width=32):
    cols = len(weight_matrix[0])

    dut._log.info(f"Running case: {case_name}")
    expected = golden_model(input_matrix, weight_matrix, active_depth)

    await reset_dut(dut)
    await load_config(dut, active_depth)
    await load_weights(dut, weight_matrix, data_width)
    await load_activations(dut, input_matrix, active_depth, data_width)
    await start_run(dut)
    dut.result_ready.value = 0

    timeout = 0
    while int(dut.result_valid.value) == 0:
        await RisingEdge(dut.clk)
        timeout += 1
        assert timeout < 2000, "Timeout waiting for result_valid before reset"

    dut.rst_n.value = 0
    dut.start.value = 0
    dut.cfg_valid.value = 0
    dut.weight_valid.value = 0
    dut.act_valid.value = 0

    await RisingEdge(dut.clk)
    assert int(
        dut.result_valid.value) == 0, "result_valid was not cleared by reset during run"
    await RisingEdge(dut.clk)
    assert int(
        dut.result_valid.value) == 0, "result_valid stayed high during reset"

    dut.rst_n.value = 1
    await RisingEdge(dut.clk)

    for _ in range(5):
        await RisingEdge(dut.clk)
        assert int(
            dut.result_valid.value) == 0, "DUT produced stale result after reset"

    dut.result_ready.value = 0

    await load_config(dut, active_depth)
    await load_weights(dut, weight_matrix, data_width)
    await load_activations(dut, input_matrix, active_depth, data_width)
    await start_run(dut)

    rtl_result = await collect_results(
        dut,
        active_depth=active_depth,
        cols=cols,
        psum_width=psum_width,
    )

    dut._log.info(f"Expected: {expected}")
    dut._log.info(f"RTL:      {rtl_result}")

    assert rtl_result == expected, f"{case_name} output mismatch after reset"
    dut._log.info(f"Case passed: {case_name}")

# ==========================================
# 6.(Test Data)
# ==========================================


def identity_like_case():
    active_depth = 4
    input_matrix = [
        [1, 2, 3, 4],
        [5, 6, 7, 8],
        [1, 1, 1, 1],
        [2, 2, 2, 2],
    ]
    weight_matrix = [
        [1, 0, 0, 0],
        [0, 1, 0, 0],
        [0, 0, 1, 0],
        [0, 0, 0, 1],
    ]
    return input_matrix, weight_matrix, active_depth


def signed_case():
    active_depth = 4
    input_matrix = [
        [1, -2, 3, -4],
        [-1, 2, -3, 4],
        [2, 2, -2, -2],
        [-3, 1, 0, 5],
    ]
    weight_matrix = [
        [1, -1, 2, 0],
        [-2, 1, 0, 1],
        [0, 2, -1, 1],
        [1, 0, 1, -2],
    ]
    return input_matrix, weight_matrix, active_depth


def short_depth_case():
    active_depth = 3
    input_matrix = [
        [3, 1, -2, 0],
        [-1, 4, 2, 2],
        [2, -3, 5, 1],
    ]
    weight_matrix = [
        [1, 2, 0, -1],
        [0, -1, 1, 2],
        [2, 0, -2, 1],
        [-1, 1, 1, 0],
    ]
    return input_matrix, weight_matrix, active_depth


def random_case(rows=4, cols=4, active_depth=5):
    input_matrix = [
        [random.randint(-4, 4) for _ in range(rows)]
        for _ in range(active_depth)
    ]
    weight_matrix = [
        [random.randint(-4, 4) for _ in range(cols)]
        for _ in range(rows)
    ]
    return input_matrix, weight_matrix, active_depth


def depth_variation_case(active_depth, rows=4, cols=4):
    input_matrix = [
        [((m + 1) * (k + 2)) % 9 - 4 for k in range(rows)]
        for m in range(active_depth)
    ]
    weight_matrix = [
        [((k + 2) * (c + 1)) % 7 - 3 for c in range(cols)]
        for k in range(rows)
    ]
    return input_matrix, weight_matrix, active_depth


def signed_boundary_case():
    active_depth = 4
    input_matrix = [
        [127, -128, 1, -1],
        [-128, 127, -1, 1],
        [1, 0, -128, 127],
        [0, -1, 127, -128],
    ]
    weight_matrix = [
        [1, -1, 127, -128],
        [-128, 127, -1, 1],
        [0, 1, -128, 127],
        [127, 0, 1, -1],
    ]
    return input_matrix, weight_matrix, active_depth


def zero_case(rows=4, cols=4, active_depth=4):
    input_matrix = [[0 for _ in range(rows)] for _ in range(active_depth)]
    weight_matrix = [[0 for _ in range(cols)] for _ in range(rows)]
    return input_matrix, weight_matrix, active_depth


def result_ready_backpressure_case(rows=4, cols=4, active_depth=4):
    input_matrix = [[(m + k) % 5 - 2 for k in range(rows)]
                    for m in range(active_depth)]
    weight_matrix = [[(k + c) % 5 - 2 for c in range(cols)]
                     for k in range(rows)]
    return input_matrix, weight_matrix, active_depth


def reset_during_run_case():
    active_depth = 4
    input_matrix = [
        [1, -1, 2, 0],
        [-2, 1, 0, 2],
        [0, 2, -1, 1],
        [2, 0, 1, -2],
    ]
    weight_matrix = [
        [1, 0, -1, 2],
        [-1, 2, 0, 1],
        [2, -2, 1, 0],
        [0, 1, 2, -1],
    ]
    return input_matrix, weight_matrix, active_depth

# ==========================================
# 7.(Top Module Testbench)
# ==========================================


@cocotb.test()
async def test_top_module_ready_valid(dut):
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())

    input_matrix, weight_matrix, active_depth = identity_like_case()
    await run_case(dut, "identity_like", input_matrix, weight_matrix, active_depth)

    input_matrix, weight_matrix, active_depth = signed_case()
    await run_case(dut, "signed", input_matrix, weight_matrix, active_depth)

    input_matrix, weight_matrix, active_depth = short_depth_case()
    await run_case(dut, "short_depth", input_matrix, weight_matrix, active_depth)

    input_matrix, weight_matrix, active_depth = random_case()
    await run_case(dut, "random", input_matrix, weight_matrix, active_depth)

    for depth in [1, 2, 5, 8]:
        input_matrix, weight_matrix, active_depth = depth_variation_case(depth)
        await run_case(dut, f"depth_{depth}", input_matrix, weight_matrix, active_depth)

    input_matrix, weight_matrix, active_depth = signed_boundary_case()
    await run_case(dut, "signed_boundary", input_matrix, weight_matrix, active_depth)

    input_matrix, weight_matrix, active_depth = identity_like_case()
    await run_case(
        dut,
        "identity_like_backpressure",
        input_matrix,
        weight_matrix,
        active_depth,
        backpressure=True,
    )

    input_matrix, weight_matrix, active_depth = zero_case()
    await run_case(dut, "zero", input_matrix, weight_matrix, active_depth)

    input_matrix, weight_matrix, active_depth = result_ready_backpressure_case()
    await run_case(
        dut,
        "result_ready_backpressure",
        input_matrix,
        weight_matrix,
        active_depth,
        result_hold_check=True,
    )

    input_matrix, weight_matrix, active_depth = reset_during_run_case()
    await run_reset_during_run_case(
        dut,
        "reset_during_run",
        input_matrix,
        weight_matrix,
        active_depth,
    )
