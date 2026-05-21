import os
from cocotb_test.simulator import run


def test_pe():

    current_dir = os.path.dirname(os.path.abspath(__file__))

    run(
        verilog_sources=[os.path.join(current_dir, "top_module.v"),
                         os.path.join(current_dir, "input_buffer.v"),
                         os.path.join(current_dir, "systolic_array.v"),
                         os.path.join(current_dir, "pe.v")],
        toplevel="top_module",
        module="test_top_module",
        simulator="icarus",

        defines=["COCOTB_SIM=1"],
    )


if __name__ == "__main__":
    test_pe()
