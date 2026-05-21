import os
from cocotb_test.simulator import run


def test_pe():

    current_dir = os.path.dirname(os.path.abspath(__file__))

    run(
        # path of Verilog file (pe.v)
        verilog_sources=[os.path.join(current_dir, "pe.v")],
        toplevel="pe",            # module name (module pe)
        module="test_pe_random",  # Python test file name (test_pe.py)
        simulator="icarus",       # Simulator is Icarus Verilog
    )


if __name__ == "__main__":
    test_pe()
