SHELL := /bin/bash
.DEFAULT_GOAL := smoke
JOBS ?= 3
REPORT := reports/nf_fifo

.PHONY: smoke regression lint synth check
smoke:
	bash scripts/fifo.sh 4 2 smoke

regression:
	@mkdir -p $(REPORT)/{regression,coverage}
	@for w in 4 1 8; do for d in 1 2 4 8; do echo $$w $$d; done; done | \
	    xargs -P$(JOBS) -n2 bash -c 'bash scripts/fifo.sh "$$1" "$$2" regression' _
	python3 scripts/report_fifo.py

lint synth:
	@mkdir -p $(REPORT)/{lint,synthesis}
	@set -o pipefail; bash scripts/check_fifo.sh $@ | tee $(REPORT)/$(if $(filter lint,$@),lint,synthesis)/matrix.txt

check: lint synth regression

.PHONY: packet
packet:
	@mkdir -p build/packet reports/nf_packet_ctrl
	verilator --lint-only -Wall rtl/nf_packet_ctrl.sv
	yosys -Q -p 'read_verilog -sv rtl/nf_packet_ctrl.sv; synth -top nf_packet_ctrl; check -assert; select -assert-none t:*LATCH*; stat' > build/packet/synth.log
	cd build/packet && PYTHONDONTWRITEBYTECODE=1 $(MAKE) -f $(CURDIR)/verification/unit/nf_packet_ctrl/Makefile ROOT=$(CURDIR) sim
	python3 scripts/report_packet.py

.PHONY: arbiter ihp
arbiter:
	@mkdir -p build/arbiter reports/nf_arbiter
	verilator --lint-only -Wall rtl/nf_arbiter.sv
	yosys -Q -p 'read_verilog -sv rtl/nf_arbiter.sv; synth -nordff -top nf_arbiter; check -assert; select -assert-none t:*LATCH*; stat' > build/arbiter/synth.log
	cd build/arbiter && PYTHONDONTWRITEBYTECODE=1 $(MAKE) -f $(CURDIR)/verification/unit/nf_arbiter/Makefile ROOT=$(CURDIR) sim
	python3 scripts/report_arbiter.py

ihp:
	python3 scripts/map_ihp.py

.PHONY: credit
credit:
	@mkdir -p reports/nf_credit_ctrl
	@printf '%s\n' 1 2 3 4 8 | xargs -n1 -P$(JOBS) bash scripts/credit.sh
	python3 scripts/report_credit.py

.PHONY: crossbar
crossbar:
	@mkdir -p reports/nf_crossbar
	@printf '%s\n' 8 4 1 | xargs -n1 -P$(JOBS) bash scripts/crossbar.sh
	python3 scripts/report_crossbar.py

.PHONY: router wrapper integrated-ihp
router wrapper:
	@set -e; top=$(if $(filter router,$@),nanofabric_router,tt_um_nanofabric); \
	verilator --lint-only -Wall --top-module $$top rtl/*.sv; \
	mkdir -p build/router/$$top reports/router; \
	(cd build/router/$$top && PYTHONDONTWRITEBYTECODE=1 $(MAKE) -f $(CURDIR)/verification/unit/router/Makefile ROOT=$(CURDIR) TOPLEVEL=$$top sim); \
	python3 scripts/report_router.py $$top

integrated-ihp:
	python3 scripts/map_ihp.py --integrated

.PHONY: mutations
mutations:
	PYTHONDONTWRITEBYTECODE=1 python3 scripts/mutate_router.py
