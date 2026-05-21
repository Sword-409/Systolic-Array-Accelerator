TOPLEVEL_LANG = verilog

SIM ?= icarus
TOPLEVEL ?= top_module
MODULE ?= tb_top

RTL_DIR = ../rtl

ifeq ($(TOPLEVEL),pe)
VERILOG_SOURCES = $(RTL_DIR)/pe.v
endif

ifeq ($(TOPLEVEL),systolic_array)
VERILOG_SOURCES = $(RTL_DIR)/pe.v \
                  $(RTL_DIR)/systolic_array.v
endif

ifeq ($(TOPLEVEL),top_module)
VERILOG_SOURCES = $(RTL_DIR)/pe.v \
                  $(RTL_DIR)/systolic_array.v \
                  $(RTL_DIR)/input_buffer.v \
                  $(RTL_DIR)/top_module.v
endif

include $(shell cocotb-config --makefiles)/Makefile.sim
