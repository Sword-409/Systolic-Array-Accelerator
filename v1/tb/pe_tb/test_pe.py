import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


@cocotb.test()
async def test_pe(dut):
    dut.in_data.value = 0
    dut.in_psum.value = 0
    dut.in_weight.value = 0
    dut.en_weight_load.value = 0

    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())

    dut.rst_n.value = 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    dut._log.info("Reset complete")

    dut.in_weight.value = 5
    dut.en_weight_load.value = 1
    await RisingEdge(dut.clk)
    dut.en_weight_load.value = 0
    dut._log.info("Weight loaded")

    # ------------------------------------------------
    # Apply Test Vectors
    dut.in_data.value = 10
    dut.in_psum.value = 20

    # change the value of in_weight to prove weight is locked inside PE
    dut.in_weight.value = 0

    await RisingEdge(dut.clk)  # wait harware calculate
    await Timer(1, units="ns")  # small delay to ensure outputs are stable

    # ------------------------------------------------
    # Automatically Judge

    # 1. read  output values
    # note: the result is binary, need to convert to int for comparison
    actual_psum = int(dut.out_psum.value)
    actual_data = int(dut.out_data.value)

    # 2. print the results
    dut._log.info(f"Input: 10, Psum_in: 20, Weight(Locked): 5")
    dut._log.info(f"Output Psum: {actual_psum} (Expected: 70)")
    dut._log.info(f"Output Data: {actual_data} (Expected: 10)")

    # 3. make Python assert automatically
    assert actual_psum == 70, f"Calculation Error! Expected 70, got {actual_psum}"
    assert actual_data == 10, f"Pass-through Error! Expected 10, got {actual_data}"

    dut._log.info("Test Passed!")


@cocotb.test()
async def test_pe_signed(dut):
    dut.in_data.value = 0
    dut.in_psum.value = 0
    dut.in_weight.value = 0
    dut.en_weight_load.value = 0

    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())

    dut.rst_n.value = 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    dut._log.info("Reset complete")

    dut.in_weight.value = -5
    dut.en_weight_load.value = 1
    await RisingEdge(dut.clk)
    dut.en_weight_load.value = 0
    dut._log.info("Weight loaded")

    dut.in_data.value = -10
    dut.in_psum.value = 50

    await RisingEdge(dut.clk)
    await Timer(1, units="ns")

    # .signed_integer read as signed int
    actual_psum = dut.out_psum.value.signed_integer

    dut._log.info(f"Signed Test: 50 + (-10 * -5) = {actual_psum}")

    assert actual_psum == 100, f"Signed Math Failed! Expected 100, got {actual_psum}"

    dut._log.info("Signed Test Passed!")
