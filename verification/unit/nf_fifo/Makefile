SIM := verilator
TOPLEVEL_LANG := verilog
TOPLEVEL := nf_fifo
MODULE := test_nf_fifo
VERILOG_SOURCES := $(ROOT)/rtl/nf_fifo.sv
export PYTHONPATH := $(ROOT)/verification/unit/nf_fifo:$(ROOT)/verification/models:$(PYTHONPATH)
export WIDTH DEPTH MODE
COMPILE_ARGS += --coverage -GDATA_WIDTH=$(WIDTH) -GDEPTH=$(DEPTH)
BUILD_ARGS += -j3
include $(shell cocotb-config --makefiles)/Makefile.sim
