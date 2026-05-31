import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer
import random


# golden model
def model_pe(in_data, in_weight, in_psum):
    return in_psum + (in_data * in_weight)


async def reset_dut(dut):
    dut.rst_n.value = 0
    await Timer(20, units="ns")
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)


async def load_weight(dut, weight):
    dut.in_weight.value = weight
    dut.en_weight_load.value = 1
    await RisingEdge(dut.clk)
    dut.en_weight_load.value = 0


async def run_case(dut, data, weight, psum):
    await load_weight(dut, weight)
    dut.in_data.value = data
    dut.in_psum.value = psum
    await RisingEdge(dut.clk)
    await Timer(1, units="ns")
    return dut.out_psum.value.signed_integer


async def check_case(dut, name, data, weight, psum):
    result = await run_case(dut, data, weight, psum)
    expected = model_pe(data, weight, psum)

    assert result == expected, (
        f"{name} FAILED: "
        f"data={data}, weight={weight}, psum={psum}, "
        f"expected={expected}, got={result}"
    )

    dut._log.info(f"{name} passed")


@cocotb.test()
async def test_pe_all(dut):
    cocotb.start_soon(Clock(dut.clk, 10, units="ns").start())

    await reset_dut(dut)

    await check_case(
        dut,
        name="basic",
        data=10,
        weight=5,
        psum=20
    )

    await check_case(
        dut,
        name="signed_positive_result",
        data=-10,
        weight=-5,
        psum=50
    )

    await check_case(
        dut,
        name="signed_negative_result",
        data=10,
        weight=-5,
        psum=20
    )

    for i in range(100):
        data = random.randint(-128, 127)
        weight = random.randint(-128, 127)
        psum = random.randint(-1000, 1000)

        await check_case(
            dut,
            name=f"random_case_{i}",
            data=data,
            weight=weight,
            psum=psum
        )

    dut._log.info("All PE tests PASSED!")
