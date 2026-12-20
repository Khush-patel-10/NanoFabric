SIM := verilator
TOPLEVEL_LANG := verilog
TOPLEVEL := nf_crossbar
MODULE := test_nf_crossbar
VERILOG_SOURCES := $(ROOT)/rtl/nf_crossbar.sv
export PYTHONPATH := $(ROOT)/verification/unit/nf_crossbar:$(ROOT)/verification/models:$(PYTHONPATH)
export WIDTH
COMPILE_ARGS += --coverage -GDATA_WIDTH=$(WIDTH)
BUILD_ARGS += -j2
include $(shell cocotb-config --makefiles)/Makefile.sim
