import os
from cocotb_test.simulator import run


def test():

    current_dir = os.path.dirname(os.path.abspath(__file__))

    run(
        # path of Verilog file
        verilog_sources=[
            os.path.join(current_dir, "..", "rtl", "pe.v"),
            os.path.join(current_dir, "..", "rtl", "systolic_array.v"),
            os.path.join(current_dir, "..", "rtl", "input_buffer.v"),
            os.path.join(current_dir, "..", "rtl", "top_module.v"),
        ],
        toplevel="top_module",            # module name
        module="tb_top",  # Python test file name
        simulator="icarus",       # Simulator is Icarus Verilog
        force_compile=True,  # Force recompilation of Verilog sources
        sim_build=os.path.join(current_dir, "sim_build"),
        waves=True,             # Enable waveform generation
    )


if __name__ == "__main__":
    test()
