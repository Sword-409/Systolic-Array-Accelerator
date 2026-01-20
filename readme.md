# 4x4 Systolic Array AI Accelerator (Weight Stationary)

![Verilog](https://img.shields.io/badge/Verilog-2005-blue.svg)
![Python](https://img.shields.io/badge/Python-3.8+-yellow.svg)
![Verification](https://img.shields.io/badge/Cocotb-Co--Simulation-green.svg)

## Project Overview
This project implements a high-performance **Systolic Array (4x4)** based AI accelerator targeting edge inference. The design features a **Weight Stationary** dataflow to optimize memory bandwidth and is rigorously verified using a **UVM-style Cocotb environment** with real-world MNIST data.

**Key Features:**
* **Language**: Verilog (RTL), Python (Verification).
* **Architecture**: **Weight Stationary (WS)** dataflow. 
    * *Note: Weights are pre-loaded into PE registers to maximize data reuse during the inference phase, minimizing memory bandwidth.*
* **Verification**: Rigorously verified using a **UVM-style Cocotb environment** with real-world MNIST data.

**Key Highlights:**
* **Bit-True Matching**: RTL simulation outputs match perfectly with the PyTorch Golden Model.
* **Latency Compensation**: Solved critical timing alignment issues caused by SRAM read latency.

## System Architecture
The accelerator consists of three main stages: **Input Buffer (with Skew Logic)**, **Systolic PE Array**, and **Post-Processing Accumulator**.

![Architecture Diagram](docs/Architecture.png)
* **Input Buffer**: Handles data skewing requirements for the systolic array and manages SRAM read latency compensation.
* **PE Array (4x4)**: Implements the **Weight Stationary** dataflow. Each PE performs MAC (Multiply-Accumulate) operations and passes data downstream.
* **Accumulator**: A parallel unit designed to capture streaming partial sums from the array and convert them into stationary final results for the testbench.

## Repository Structure
```text
.
├── rtl/                 # Synthesizable Verilog Source Code
│   ├── top_module.v     # Top-level integration logic
│   ├── systolic_array.v # 4x4 Processing Element Mesh
│   ├── pe.v             # MAC Unit (Processing Element)
│   └── input_buffer.v   # Multi-bank SRAM Buffer
├── tb/                  # Verification Environment
│   ├── top_tb/          # Top-level Testbench
│   │   ├── __pycache__/
│   │   ├── demo_data/
│   │   ├── sim_build/   # Test Result (VCD/VPP File)
│   │   ├── sim_data/    # Generated Test Vectors (Hex)
│   │   ├── generate_hex_local.py   # MNIST Quantization & Hex Gen
│   │   ├── input_buffer.v      # Multi-bank SRAM Buffer
│   │   ├── pe.v                # MAC Unit (Processing Element)
│   │   ├── systolic_array.v    # 4x4 Processing Element Mesh
│   │   ├── top_module.v        # Top-level integration logic
│   │   ├── test_top_module.py  # Cocotb Test Driver
│   │   ├── run.py              # Simulation Build Script
│   │   └── top_module.gtkw     # GTKWave Waveform Config
│   ├── pe_tb/                  # PE Testbench
│   └── systolic_array_tb/      # Systolic Array Testbench
├── docs/                # Screenshots & Diagrams
├── .gitignore
└── readme.md
```

## Prerequisites
* **Simulator**: Icarus Verilog
* **Waveform Viewer**: GTKWave
* **Python Environment**: **`pip install cocotb torch torchvision numpy`**

## How to Run
**1.Generate Test Vector**: Run the Python script to resize/quantize images, and generate the Hex files in the simulation directory. 
* *(Note: A random subset of 20 MNIST images is pre-loaded in the demo_data/ directory, allowing you to run the simulation immediately without downloading the full dataset.)*

```bash
cd tb/top_tb
python generate_hex_local.py
```

**2.Run Simulation**: Navigate to the testbench directory (tb/top_tb/) and execute the run.py.

```bash
python run.py
```

**3.View Waveforms**: Open the waveform with the pre-saved configuration file.

```bash
gtkwave top_module.vcd top_module.gtkw
```

## Verification Results
**Bit-True Verification Log**

The RTL simulation outputs match perfectly with the PyTorch reference model. (Log showing "Test Passed" and matching array outputs)

![Test Pass](docs/Test_Pass.png)

**Waveform Analysis**

The waveform demonstrates the clear 'done' signal assertion and stable valid data on 'out_psum'.

![GTK Wave](docs/GTK_Wave.png)

## Technical Challenges & Solutions
**1.Timing Alignment & SRAM Latency**
* **Challenge**: The simulation initially failed intermittently because the data fetched from the Input Buffer was misaligned by one cycle due to SRAM read latency.
* **Solution**: Analyzed the waveform and identified the "off-by-one" error. Refined the FSM control logic to implement a look-ahead counter mechanism (cnt > i), ensuring valid data arrives at the PE array exactly when needed.

**2.Stream-to-Static Data Conversion**
* **Challenge**: The Systolic Array outputs data in a streaming (diagonal) fashion, making it difficult for the Testbench to capture the full result matrix at a single timestamp.
* **Solution**: Designed a dedicated Accumulator Module at the output stage. It uses parallel registers to latch the valid partial sums as they ripple out of the array, holding the final result static for the verification logic to read.