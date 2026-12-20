SIM := verilator
TOPLEVEL_LANG := verilog
TOPLEVEL := nf_packet_ctrl
MODULE := test_nf_packet_ctrl
VERILOG_SOURCES := $(ROOT)/rtl/nf_packet_ctrl.sv
export PYTHONPATH := $(ROOT)/verification/unit/nf_packet_ctrl:$(ROOT)/verification/models:$(PYTHONPATH)
COMPILE_ARGS += --coverage
BUILD_ARGS += -j3
include $(shell cocotb-config --makefiles)/Makefile.sim
