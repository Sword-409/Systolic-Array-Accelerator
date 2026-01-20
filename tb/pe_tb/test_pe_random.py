import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer
import random


def model_pe(in_data, in_weight, in_psum):
    return in_psum + (in_data * in_weight)


@cocotb.test()
async def test_pe_random(dut):

    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())
    dut.rst_n.value = 0
    await Timer(20, units="ns")
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)

    for i in range(100):
        rand_weight = random.randint(-128, 127)
        rand_data = random.randint(-128, 127)
        rand_psum = random.randint(-1000, 1000)

        dut.in_weight.value = rand_weight
        dut.en_weight_load.value = 1
        await RisingEdge(dut.clk)
        dut.en_weight_load.value = 0

        dut.in_data.value = rand_data
        dut.in_psum.value = rand_psum

        await RisingEdge(dut.clk)
        await Timer(1, units="ns")

        hw_result = dut.out_psum.value.signed_integer

        expected_result = model_pe(rand_data, rand_weight, rand_psum)

        if i % 10 == 0:
            dut._log.info(
                f"Test {i}: {rand_psum} + ({rand_data} * {rand_weight})")

        assert hw_result == expected_result, \
            f"Error at loop {i}!\n" \
            f"Inputs: Weight={rand_weight}, Data={rand_data}, Psum={rand_psum}\n" \
            f"Hardware: {hw_result} vs Model: {expected_result}"

    dut._log.info("All 100 random tests PASSED!")
