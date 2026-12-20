SIM ?= icarus
TOPLEVEL_LANG ?= verilog
TOPLEVEL := tb
# MODULE is used by Cocotb 1.x; COCOTB_TEST_MODULES is used by Cocotb 2.x.
MODULE := test
COCOTB_TEST_MODULES := test

ROOT := $(abspath ..)
SRC_DIR := $(ROOT)/src
PROJECT_SOURCES := nf_fifo.sv nf_packet_ctrl.sv nf_arbiter.sv nf_credit_ctrl.sv nf_crossbar.sv nanofabric_router.sv tt_um_nanofabric.sv

ifeq ($(GATES),yes)
SIM_BUILD := sim_build/gl
COMPILE_ARGS += -DGL_TEST -DFUNCTIONAL -DSIM
PDK ?= ihp-sg13g2
PDK_CELL_PREFIX := $(patsubst ihp-%,%,$(PDK))
PDK_LIBS_REF := $(PDK_ROOT)/$(PDK)/libs.ref
VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_io/verilog/$(PDK_CELL_PREFIX)_io.v
VERILOG_SOURCES += $(wildcard $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_udp.v)
VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_stdcell.v
VERILOG_SOURCES += $(CURDIR)/gate_level_netlist.v
else
SIM_BUILD := sim_build/rtl
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))
endif

VERILOG_SOURCES += $(CURDIR)/tb.v
COMPILE_ARGS += -I$(SRC_DIR)
export PYTHONPATH := $(ROOT)/verification/unit/router:$(ROOT)/verification/models:$(PYTHONPATH)

include $(shell cocotb-config --makefiles)/Makefile.sim
