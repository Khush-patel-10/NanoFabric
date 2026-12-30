SIM := verilator
MODULE := test_v2
TOPLEVEL := tt_um_nanofabric_v2
TOPLEVEL_LANG := verilog
VERILOG_SOURCES := $(ROOT)/rtl/nf_crossbar.sv $(sort $(wildcard $(RTL)/*.sv))
CUSTOM_COMPILE_DEPS := $(RTL)/nf_v2_config.svh
COMPILE_ARGS += -I$(RTL) -GNUM_VCS=$(VCS) -GFIFO_DEPTH=$(DEPTH) -GCREDIT_DEPTH=$(CREDITS)
ifeq ($(NETWORK),1)
LINK_DEPTH ?= 2
B_VCS ?= 1
REUSE ?= 0
export LINK_DEPTH B_VCS REUSE
COMPILE_ARGS += -GENABLE_CREDIT_REUSE=1\'b$(REUSE)
COMPILE_ARGS += -GLINK_DEPTH=$(LINK_DEPTH) -GB_VCS=$(B_VCS)
else
COMPILE_ARGS += -GNETWORK=1\'b0 -GNUM_EVENT_CNTS=2
endif
ifneq ($(ARB),)
COMPILE_ARGS += -DNF_V2_EVAL -GWEIGHT_WIDTH=$(WW) -GENABLE_WRR=1\'b$(WRR) -GENABLE_QOS=1\'b$(QOS)
export ARB WW WRR QOS
ifneq ($(ARB),Adaptive)
COMPILE_ARGS += -GENABLE_ADAPTIVE=1\'b0
endif
endif
export RUNTIME PMU NF_ERROR NF_RES NF_CREDIT
ifneq ($(NF_CREDIT),on)
COMPILE_ARGS += -GENABLE_WATCHDOG=1\'b0 -GENABLE_DYNAMIC_CREDIT=1\'b0
endif
ifneq ($(NF_RES),on)
COMPILE_ARGS += -GENABLE_RUNTIME_VC=1\'b0 -GENABLE_QOS_MAP=1\'b0 -GENABLE_DIAG=1\'b0
endif
ifneq ($(NF_ERROR),1)
COMPILE_ARGS += -GENABLE_ERROR=1\'b0
endif
ifeq ($(PMU),wide)
COMPILE_ARGS += -GCYCLE_CNT_WIDTH=17 -GEVENT_CNT_WIDTH=18
else ifeq ($(PMU),)
COMPILE_ARGS += -GENABLE_PMU=1\'b0
endif
ifeq ($(filter 1,$(MUTANT) $(RUNTIME)),)
COMPILE_ARGS += --coverage
endif
BUILD_ARGS += -j3 OPT_FAST=-O0 OPT_GLOBAL=-O0
export PYTHONPATH := $(ROOT)/verification/unit/v2:$(ROOT)/verification/models:$(PYTHONPATH)
export VCS DEPTH CREDITS PROFILE
include $(shell cocotb-config --makefiles)/Makefile.sim
