SIM := verilator
TOPLEVEL_LANG := verilog
TOPLEVEL := nf_credit_ctrl
MODULE := test_nf_credit_ctrl
VERILOG_SOURCES := $(ROOT)/rtl/nf_credit_ctrl.sv
export PYTHONPATH := $(ROOT)/verification/unit/nf_credit_ctrl:$(ROOT)/verification/models:$(PYTHONPATH)
export DEPTH
COMPILE_ARGS += --coverage -GCREDIT_DEPTH=$(DEPTH)
BUILD_ARGS += -j2
include $(shell cocotb-config --makefiles)/Makefile.sim
