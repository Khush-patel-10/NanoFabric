SIM := verilator
TOPLEVEL_LANG := verilog
MODULE := test_router
VERILOG_SOURCES := $(sort $(wildcard $(ROOT)/rtl/*.sv))
export PYTHONPATH := $(ROOT)/verification/unit/router:$(ROOT)/verification/models:$(PYTHONPATH)
COMPILE_ARGS += --coverage
BUILD_ARGS += -j3
include $(shell cocotb-config --makefiles)/Makefile.sim
