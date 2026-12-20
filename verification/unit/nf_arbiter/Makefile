SIM := verilator
TOPLEVEL_LANG := verilog
TOPLEVEL := nf_arbiter
MODULE := test_nf_arbiter
VERILOG_SOURCES := $(ROOT)/rtl/nf_arbiter.sv
export PYTHONPATH := $(ROOT)/verification/unit/nf_arbiter:$(ROOT)/verification/models:$(PYTHONPATH)
COMPILE_ARGS += --coverage
BUILD_ARGS += -j3
include $(shell cocotb-config --makefiles)/Makefile.sim
