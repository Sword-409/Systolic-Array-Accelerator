# Vivado Synthesis and Timing Report

## 1. Overview

This document summarizes the Vivado post-synthesis resource utilization and timing analysis for the systolic-array-based matrix multiplication accelerator.

The purpose of this analysis is to verify that the V2 RTL design can be synthesized into FPGA hardware and to report basic design metrics, including resource utilization and clock timing results.

This report focuses on Vivado-generated synthesis and timing data. Latency and throughput analysis are left as future work because they require a more detailed transaction-level latency measurement methodology.

---

## 2. Tool and Target

| Item          | Value                            |
| ------------- | -------------------------------- |
| Tool          | Vivado 2023.2                    |
| Design Top    | `top_module`                     |
| Target Device | Xilinx Artix-7 `xc7a35tcpg236-1` |
| Design State  | Synthesized                      |
| RTL Source    | V2 RTL                           |

The analysis was performed after synthesis. No implementation, placement, routing, or bitstream generation was included in this report.

---

## 3. Synthesis Result

The V2 RTL was successfully synthesized in Vivado.

This confirms that the RTL design is synthesizable and can be mapped to FPGA resources such as LUTs, flip-flops, distributed RAM, and clocking resources.

---

## 4. Resource Utilization

The post-synthesis utilization report is summarized below.

| Resource        |  Used | Available | Utilization |
| --------------- | ----: | --------: | ----------: |
| Slice LUTs      | 3,364 |    20,800 |      16.17% |
| LUT as Logic    | 3,316 |    20,800 |      15.94% |
| LUT as Memory   |    48 |     9,600 |       0.50% |
| Slice Registers | 5,855 |    41,600 |      14.07% |
| Block RAM Tile  |     0 |        50 |       0.00% |
| DSPs            |     0 |        90 |       0.00% |
| Bonded IOB      |    89 |       106 |      83.96% |
| BUFGCTRL        |     1 |        32 |       3.13% |

### Observation

The design uses a moderate amount of LUT and register resources on the selected Artix-7 target. The utilization is mainly logic/register based, with no inferred DSP or BRAM resources in the synthesized result.

The I/O utilization is relatively high because the current top-level interface exposes multiple data, control, and ready/valid signals directly at the top level. For future FPGA integration, the interface could be wrapped or serialized using a more compact bus interface to reduce external pin usage.

---

## 5. Timing Analysis

Two clock constraints were evaluated:

1. A 10 ns clock period, corresponding to 100 MHz.
2. An 11 ns clock period, corresponding to approximately 90.9 MHz.

### 5.1 100 MHz Timing Attempt

| Metric                  |          Value |
| ----------------------- | -------------: |
| Clock Period            |      10.000 ns |
| Target Frequency        |    100.000 MHz |
| WNS                     |      -0.915 ns |
| TNS                     |     -15.163 ns |
| Setup Failing Endpoints |             29 |
| Hold Slack              |       0.154 ns |
| Hold Failing Endpoints  |              0 |
| Result                  | Timing Not Met |

The design did not meet the 100 MHz timing constraint after synthesis. The worst setup path missed timing by 0.915 ns.

The failing setup path was reported from `active_depth_reg[2]` to a PE output partial-sum register inside the systolic array. The reported data path delay was 10.797 ns, with 15 logic levels. The delay was split between logic delay and routing delay.

This indicates that the current design is close to 100 MHz but would require further timing optimization to close timing at this frequency.

### 5.2 90.9 MHz Timing Baseline

| Metric                  |      Value |
| ----------------------- | ---------: |
| Clock Period            |  11.000 ns |
| Target Frequency        | 90.909 MHz |
| WNS                     |   0.085 ns |
| TNS                     |   0.000 ns |
| Setup Failing Endpoints |          0 |
| Hold Slack              |   0.154 ns |
| Hold Failing Endpoints  |          0 |
| Result                  | Timing Met |

With an 11 ns clock constraint, all user-specified timing constraints were met.

The current post-synthesis baseline operating frequency is therefore approximately:

```text
1 / 11 ns = 90.909 MHz
```

---

## 6. Timing Summary

| Constraint |   Frequency |       WNS |        TNS | Failing Endpoints | Result  |
| ---------- | ----------: | --------: | ---------: | ----------------: | ------- |
| 10 ns      | 100.000 MHz | -0.915 ns | -15.163 ns |                29 | Not Met |
| 11 ns      |  90.909 MHz |  0.085 ns |   0.000 ns |                 0 | Met     |

The design is close to meeting 100 MHz but currently achieves timing closure at approximately 90.9 MHz in post-synthesis analysis.

---

## 7. Current Baseline

The current V3 baseline is:

| Item                      | Baseline                  |
| ------------------------- | ------------------------- |
| Tool                      | Vivado 2023.2             |
| Target Device             | Artix-7 `xc7a35tcpg236-1` |
| Design State              | Post-Synthesis            |
| Timing-Clean Clock Period | 11 ns                     |
| Timing-Clean Frequency    | 90.909 MHz                |
| LUT Utilization           | 3,364 / 20,800            |
| Register Utilization      | 5,855 / 41,600            |
| DSP Usage                 | 0 / 90                    |
| BRAM Usage                | 0 / 50                    |

---

## 8. Known Limitations

This report is based on post-synthesis analysis only.

The following items are not included in the current V3 report:

* post-implementation timing analysis,
* placement and routing result,
* bitstream generation,
* physical FPGA validation,
* power estimation,
* latency measurement,
* throughput calculation.

Latency and throughput are intentionally excluded from this report because they require a clearly defined transaction-level measurement method, including active depth, input loading behavior, result drain behavior, and start-to-done cycle counting.

---

## 9. Future Work

Future improvements may include:

* running implementation to obtain post-place-and-route timing results,
* analyzing the critical setup path in more detail,
* optimizing long combinational paths inside the systolic array or controller,
* reducing top-level I/O usage with a wrapper interface,
* adding pipeline stages if required for higher frequency closure,
* measuring start-to-done latency from simulation,
* calculating effective throughput based on measured transaction latency,
* adding power estimation using Vivado power analysis.

---

## 10. Conclusion

Vivado synthesis successfully completed for the V2 RTL design targeting an Artix-7 FPGA.

The design did not meet the initial 100 MHz timing target, with WNS = -0.915 ns and 29 setup failing endpoints. After relaxing the clock period to 11 ns, the design met timing with WNS = 0.085 ns and no setup failing endpoints.

The current post-synthesis baseline frequency is therefore approximately 90.9 MHz. Resource utilization is moderate for LUTs and registers, with no DSP or BRAM usage inferred in the current synthesized design.
