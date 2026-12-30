module tt_um_nanofabric_v2 #(parameter int NUM_INPUTS = 2, NUM_OUTPUTS = 2, FLIT_WIDTH = 3, NUM_VCS = 2, FIFO_DEPTH = 1, CREDIT_DEPTH = 2, WEIGHT_WIDTH = 2, AGE_WIDTH = 3, parameter bit ENABLE_WRR = 1, ENABLE_QOS = 1, ENABLE_AGING = 1, ENABLE_ADAPTIVE = 1,
    parameter bit ENABLE_CONFIG = 1, ENABLE_PMU = 1, ENABLE_ERROR = 1,
    parameter bit ENABLE_RUNTIME_VC = 1, ENABLE_QOS_MAP = 1, ENABLE_DIAG = 1,
    parameter bit ENABLE_CREDIT_CHECK = 1, ENABLE_FIRST_FAULT = 1,
    parameter bit ENABLE_EXTENDED_PMU = 1,
    parameter bit ENABLE_WATCHDOG = 1, ENABLE_WATCHDOG_SELECT = 1, ENABLE_DYNAMIC_CREDIT = 1,
    parameter int WATCHDOG_WIDTH = 3,
    parameter int CYCLE_CNT_WIDTH = 8, EVENT_CNT_WIDTH = 8, NUM_EVENT_CNTS = 1,
    parameter int LINK_DEPTH = 1, B_VCS = 2,
    parameter bit ENABLE_CREDIT_REUSE = 1, NETWORK = 1
) (
`ifdef NF_V2_EVAL
    // Simulation and sizing harness only. The TT build never defines this.
    input wire [1:0] cfg_mode,
    input wire [AGE_WIDTH-1:0] cfg_threshold,
    input wire [NUM_INPUTS*NUM_VCS*WEIGHT_WIDTH-1:0] cfg_weights,
    input wire cfg_restart,
`endif
    input wire [7:0] ui_in, uio_in,
    output wire [7:0] uo_out, uio_out, uio_oe,
    input wire ena, clk, rst_n
);
    wire pause = !(|uio_in[3:0]) && |ui_in[7:6];
    wire [7:0] data_out, read_data, pmu_data;
    wire [13:0] pmu_events;
    wire [7:0] error_data, credit_data;
    wire timeout_event;
    // Bit order, low first: A->B VC0/1, B->A VC0/1.
    wire [3:0] mismatch;
    wire inconsistent = rst_n && (|mismatch);
    wire credit_fault, allocation_fault, malformed, unsupported, armed, error_event;
    wire [1:0] invalid_vc;
    wire payload = pause && ui_in[7:6] == 2'b11;
    localparam bit EXTENDED = ENABLE_EXTENDED_PMU && ENABLE_PMU && NETWORK &&
                              B_VCS == 2 && NUM_EVENT_CNTS == 1;
    wire [15:0] link_events;
    wire [31:0] events = {link_events,1'b0,error_event | timeout_event,pmu_events};
    if (ENABLE_PMU) begin : monitoring
        nf_v2_pmu #(.CYCLE_CNT_WIDTH(CYCLE_CNT_WIDTH), .EVENT_CNT_WIDTH(EVENT_CNT_WIDTH),
                    .NUM_EVENT_CNTS(NUM_EVENT_CNTS), .EXTENDED(EXTENDED)) pmu (
            .clk, .rst_n, .pause, .command(ui_in), .events(events[0+:(EXTENDED ? 32 : 16)]),
            .armed, .read_data(pmu_data)
        );
    end else begin : no_monitoring
        wire _unused = &{1'b0, pmu_events, CYCLE_CNT_WIDTH, EVENT_CNT_WIDTH, NUM_EVENT_CNTS};
        assign pmu_data = '0;
        assign armed = 1'b0;
    end
    // The masked crossbar produces zero whenever management suppresses grants.
    wire [7:0] resource_data;
    assign uo_out = read_data | pmu_data | error_data | resource_data | credit_data | data_out;
`ifdef NF_V2_EVAL
    wire _unused_config = &{1'b0, ENABLE_CONFIG};
    assign read_data = '0;
    assign malformed = 1'b0;
    assign unsupported = 1'b0;
`else
    wire [1:0] cfg_mode;
    wire [AGE_WIDTH-1:0] cfg_threshold;
    wire [NUM_INPUTS*NUM_VCS*WEIGHT_WIDTH-1:0] cfg_weights;
    wire cfg_restart;
    if (ENABLE_CONFIG) begin : runtime_policy
        nf_v2_config #(.WEIGHT_BITS(NUM_INPUTS*NUM_VCS*WEIGHT_WIDTH),
            .AGE_WIDTH(AGE_WIDTH), .ENABLE_WRR(ENABLE_WRR),
            .ENABLE_QOS(ENABLE_QOS && NUM_VCS == 2),
            .ENABLE_AGING(ENABLE_AGING), .ENABLE_ADAPTIVE(ENABLE_ADAPTIVE)) policy (
            .clk, .rst_n, .pause, .command(ui_in), .read_data,
            .mode(cfg_mode), .threshold(cfg_threshold),
            .weights(cfg_weights), .restart(cfg_restart), .selector_armed(armed),
            .malformed, .unsupported
        );
    end else begin : fixed_rr
        assign cfg_mode = '0;
        assign cfg_threshold = '0;
        assign cfg_weights = '0;
        assign cfg_restart = 1'b0;
        assign read_data = '0;
        assign malformed = 1'b0;
        assign unsupported = pause && (ui_in[7:6] == 2'b01 || (payload && !armed));
    end
`endif
    localparam bit VC_CTRL = ENABLE_RUNTIME_VC && NUM_VCS == 2;
    localparam bit QOS_CTRL = ENABLE_QOS_MAP && ENABLE_QOS && NUM_VCS == 2;
    wire quiescent;
    wire [7:0] occupied;
    wire [4*NUM_VCS-1:0] credit_low, credit_high, owner_mask;
    logic dual;
    logic [1:0] cfg_high;
    wire resource = pause && ui_in[7:4] == 4'hb;
    wire [3:0] addr = ui_in[3:0];
    wire vc_write = resource && VC_CTRL && addr[3:1] == 3'b100;
    wire qos_write = resource && QOS_CTRL && addr[3:2] == 2'b11 && addr[1:0] != 3;
    localparam int CW = $clog2(CREDIT_DEPTH+1);
    localparam int LW = CREDIT_DEPTH > 1 ? $clog2(CREDIT_DEPTH) : 1;
    localparam int BANKS = NUM_OUTPUTS*NUM_VCS;
    wire [BANKS-1:0] credit_wait, timeout, trip;
    wire [3:0] allocation_sources;
    localparam bit SELECTABLE = ENABLE_WATCHDOG_SELECT && ENABLE_WATCHDOG &&
                                NETWORK && NUM_VCS == 2 && B_VCS == 2;
    wire group_write = SELECTABLE && pause && ui_in[7:1] == 7'h51; // A2/A3
    wire group_read = SELECTABLE && pause && ui_in == 8'ha4;
    logic watch_group;
    if (SELECTABLE) begin : programmable_monitor
        always_ff @(posedge clk) begin
            if (!rst_n) watch_group <= 1'b0;
            else if (group_write) watch_group <= ui_in[0];
        end
    end else begin : fixed_monitor
        assign watch_group = 1'b0;
    end
    wire [CW-1:0] capacity;
    wire [3:0] requested = {1'b0,ui_in[2:0]} + 1'b1;
    wire capacity_write = ENABLE_DYNAMIC_CREDIT && pause && ui_in[7:3] == 5'h15 &&
                          requested <= 4'(CREDIT_DEPTH);
    wire load_capacity = capacity_write && quiescent;
    wire busy_reject = !quiescent && ((vc_write && dual != addr[0]) ||
                       (capacity_write && capacity != CW'(requested)));
    if (ENABLE_DYNAMIC_CREDIT && CREDIT_DEPTH > 1) begin : limit_control
        logic [LW-1:0] limit_minus_one;
        always_ff @(posedge clk) begin
            if (!rst_n) limit_minus_one <= LW'(CREDIT_DEPTH-1);
            else if (load_capacity) limit_minus_one <= ui_in[LW-1:0];
        end
        assign capacity = CW'(limit_minus_one) + 1'b1;
    end else begin : fixed_limit
        assign capacity = CW'(CREDIT_DEPTH);
    end

    wire [WATCHDOG_WIDTH-1:0] threshold;
    wire watch_write = ENABLE_WATCHDOG && pause && ui_in[7:3] == 5'h11 &&
                       (ui_in[2:0] >> WATCHDOG_WIDTH) == 0;
    wire clear_errors = ENABLE_ERROR && pause && ui_in == 8'ha1;
    wire watch_clear = ENABLE_WATCHDOG && pause && ui_in == 8'h86;
    if (ENABLE_WATCHDOG) begin : watchdog
        if (WATCHDOG_WIDTH < 1 || WATCHDOG_WIDTH > 3) begin : bad_width
            initial $fatal(1, "Watchdog threshold must fit the three-bit command");
        end
        logic [WATCHDOG_WIDTH-1:0] setting;
        // All four assignments change together. An idempotent write is a pause.
        wire rearm = !rst_n || watch_write || watch_clear || clear_errors ||
                     (group_write && watch_group != ui_in[0]);
        wire [WATCHDOG_WIDTH-1:0] reload = !rst_n ? '0 :
            watch_write ? ui_in[WATCHDOG_WIDTH-1:0] : setting;
        always_ff @(posedge clk) begin
            setting <= reload;
        end
        assign threshold = setting;
        for (genvar k=0; k<BANKS; k++) begin : timer
            // Zero saturates and stores the sticky timeout until rearmed.
            logic [WATCHDOG_WIDTH-1:0] left;
            wire advance = !pause && !rearm && (|left);
            wire decrement = advance && credit_wait[k];
            assign timeout[k] = (|setting) && !(|left);
            assign trip[k] = decrement && left == WATCHDOG_WIDTH'(1);
            always_ff @(posedge clk) begin
                if (rearm || advance) left <= decrement ? left - 1'b1 : reload;
            end
        end
        assign timeout_event = |trip;
    end else begin : no_watchdog
        assign threshold = '0;
        assign timeout = '0;
        assign trip = 0;
        assign timeout_event = 1'b0;
    end
    wire threshold_read = ENABLE_WATCHDOG && pause && ui_in == 8'h84;
    wire timeout_read = ENABLE_WATCHDOG && pause && ui_in == 8'h85;
    wire capacity_read = ENABLE_DYNAMIC_CREDIT && pause && ui_in == 8'h87;
    wire credit_command = group_write || group_read || watch_write || watch_clear || threshold_read ||
                          timeout_read || capacity_write || capacity_read;
    assign credit_data = {8{rst_n}} & (8'(group_read && watch_group) |
                                      ({8{threshold_read}} & 8'(threshold)) |
                                      ({8{timeout_read}} & 8'(timeout)) |
                                      ({8{capacity_read}} & 8'(capacity)));
    if (VC_CTRL) begin : vc_control
        always_ff @(posedge clk) begin
            if (!rst_n) dual <= 1'b1;
            else if (vc_write && quiescent) dual <= addr[0];
        end
    end else begin : fixed_vc
        assign dual = NUM_VCS == 2;
    end
    if (QOS_CTRL) begin : qos_control
        always_ff @(posedge clk) begin
            if (!rst_n) cfg_high <= 2'b10;
            else if (qos_write) cfg_high <= addr[1:0];
        end
    end else begin : fixed_qos
        assign cfg_high = NUM_VCS == 2 && ENABLE_QOS ? 2'b10 : 2'b00;
    end

    // Parallel masks tap registered state. Consecutive reads pause every
    // transfer and return, so a host can sample a coherent group of bytes.
    wire status_read = resource && (VC_CTRL || QOS_CTRL || ENABLE_DYNAMIC_CREDIT) && addr == 0;
    wire fifo_read = resource && ENABLE_DIAG && addr == 1;
    wire credit_read = resource && ENABLE_DIAG && addr == 2;
    wire owner_read = resource && ENABLE_DIAG && addr == 3;
    localparam bit DUAL_LINK = NETWORK && B_VCS == 2;
    wire [7:0] link_credits, link_context;
    wire link_read = resource && ENABLE_DIAG && DUAL_LINK && addr == 4;
    wire context_read = resource && ENABLE_DIAG && DUAL_LINK && addr == 5;
    wire upper_read = resource && ENABLE_DIAG && CREDIT_DEPTH > 3 && addr == 4;
    wire resource_ok = vc_write || qos_write || status_read || fifo_read ||
                       credit_read || owner_read || upper_read || link_read || context_read;
    assign resource_data = {8{rst_n}} & (
        ({8{status_read}} & {4'b0,quiescent,cfg_high,dual}) |
        ({8{fifo_read}}   & 8'(occupied)) |
        ({8{credit_read}} & 8'(credit_low)) |
        ({8{owner_read}}  & 8'(owner_mask)) |
        ({8{link_read}}    & link_credits) |
        ({8{context_read}} & link_context) |
        ({8{upper_read}}  & 8'(credit_high)));
    wire _unused = &{1'b0, ena, uio_in[7:4], busy_reject, resource_ok, credit_command,
                     credit_wait, clear_errors, timeout_event};
    wire [1:0] in_valid, in_vc, out_vc;
    wire [5:0] in_data, out_data;
    wire [2*NUM_VCS-1:0] returns;
    wire [1:0] reject;
    assign uio_oe = 8'hf0;
    assign uio_out[3:0] = 0;
    for (genvar i=0; i<2; i++) begin : lane
        wire [1:0] op = uio_in[2*i+:2];
        wire [3:0] symbol = ui_in[4*i+:4];
        assign in_valid[i] = (|op) && (dual || !in_vc[i]) && !reject[i];
        assign {in_vc[i], in_data[3*i+:3]} = symbol;
        assign invalid_vc[i] = reject[i] || ((!dual || (NETWORK && !DUAL_LINK && i == 1)) && !pause &&
            (((|op) && in_vc[i]) || op == 3 || (op == 0 && symbol[3:2] == 0 && symbol[1])));
        for (genvar v=0; v<NUM_VCS; v++) begin : bank
            assign returns[i*NUM_VCS+v] = (v == 0 || (dual && (!NETWORK || DUAL_LINK || i == 0))) && ((op == 0) ?
                (!(|symbol[3:2]) && symbol[v]) : op == 2'(2+v));
        end
        assign data_out[4*i+:4] = {out_vc[i], out_data[3*i+:3]};
    end
    if (ENABLE_ERROR) begin : errors
        wire read_first = ENABLE_FIRST_FAULT && pause && ui_in == 8'ha5;
        wire clear_first = ENABLE_FIRST_FAULT && pause && ui_in == 8'ha6;
        wire bad_read = pause && ui_in[7:6] == 2'b10 &&
                        !((ENABLE_CONFIG && ui_in <= 8'h82) ||
                          (ENABLE_PMU && ui_in[5:4] == 1 &&
                           ui_in[3:0] <= (NUM_EVENT_CNTS == 2 ? 4'he : 4'hb)) ||
                          ui_in[5:1] == 5'h10 || resource_ok || credit_command || read_first || clear_first);
        wire [4:0] faults = {allocation_fault, busy_reject || (|invalid_vc), unsupported || bad_read,
                             malformed || (armed && !payload), credit_fault};
        logic [5:0] sticky;
        always_ff @(posedge clk) begin
            if (!rst_n) sticky <= '0;
            else sticky <= (clear_errors ? 6'b0 : sticky) | {inconsistent,faults};
        end
        assign error_event = inconsistent || (|faults);
        wire [7:0] first_data;
        if (ENABLE_FIRST_FAULT) begin : capture
            // Zero is empty. A new fault wins on A6. A1 only clears sticky status.
            logic [4:0] first_code;
            // Reuse each router's aggregate excess-credit alarm. Individual
            // excess banks are not exported by the router interface.
            // Only the winning group needs a priority index. Bit 3
            // wins implicitly when none of the first three bits is set.
            wire [2:0] selected = inconsistent ? mismatch[2:0] :
                                  allocation_fault ? allocation_sources[2:0] : 3'(trip);
            wire [1:0] index = {!(|selected[1:0]), !selected[0] && (selected[1] || !selected[2])};
            // Busy rejects only occur on management edges, invalid VC on data.
            wire [2:0] protocol = credit_fault ? {2'b11,!a_fault} :
                                  (|invalid_vc) ? {2'b10,!invalid_vc[0]} :
                                  {1'b0,busy_reject || (!faults[1] && faults[2]),busy_reject || faults[1]};
            wire internal_fault = inconsistent || allocation_fault;
            wire [4:0] cause = {internal_fault, !internal_fault && timeout_event,
                                internal_fault ? {!inconsistent,index} :
                                timeout_event ? {watch_group,index} : protocol};
            always_ff @(posedge clk) begin
                if (!rst_n) first_code <= 0;
                else if (clear_first || !(|first_code)) first_code <= cause;
            end
            assign first_data = {8{rst_n && read_first}} & {|first_code,2'b0,first_code};
        end else begin : no_capture
            assign first_data = 0;
        end
        assign error_data = first_data | ({8{rst_n && pause && ui_in == 8'ha0}} &
                                         {1'b0,sticky[5],|timeout,sticky[4:0]});
    end else begin : no_errors
        wire _unused_errors = &{1'b0,inconsistent,credit_fault,allocation_fault,invalid_vc,
                                malformed,unsupported,payload,armed};
        assign error_data = '0;
        assign error_event = 1'b0;
    end
    wire _unused_event = &{1'b0,error_event,events,allocation_sources,trip,ENABLE_FIRST_FAULT};
    wire [1:0] a_valid, a_vc, a_accept, a_tx, a_tag, a_final;
    wire [BANKS-1:0] a_pop;
    wire [5:0] a_input, a_output;
    wire [BANKS-1:0] a_returns, a_wait, a_occ, a_full;
    wire [2*BANKS-1:0] a_low, a_high, a_owner;
    wire [13:0] a_events;
    wire a_idle, a_fault, a_alloc, a_reused;
    nf_v2_router #(.ENABLE_CREDIT_REUSE(ENABLE_CREDIT_REUSE), .LINK_DEPTH(LINK_DEPTH), .LINK_VCS(NETWORK ? B_VCS : 1), .LINK(NETWORK ? 2'b10 : 2'b00), .NUM_INPUTS(NUM_INPUTS), .NUM_OUTPUTS(NUM_OUTPUTS),
        .FLIT_WIDTH(FLIT_WIDTH), .NUM_VCS(NUM_VCS), .FIFO_DEPTH(FIFO_DEPTH),
        .CREDIT_DEPTH(CREDIT_DEPTH), .WEIGHT_WIDTH(WEIGHT_WIDTH),
        .ENABLE_WRR(ENABLE_WRR), .ENABLE_QOS(ENABLE_QOS),
        .AGE_WIDTH(AGE_WIDTH), .ENABLE_AGING(ENABLE_AGING),
        .ENABLE_ADAPTIVE(ENABLE_ADAPTIVE)) router (
        .cfg_mode, .cfg_high, .cfg_weights, .cfg_threshold, .cfg_restart,
        .clk, .rst_n, .pause, .in_data(a_input), .in_valid(a_valid), .in_vc(a_vc),
        .in_accept(a_accept), .returns(a_returns), .out_valid(a_tx),
        .capacity, .new_capacity(CW'(requested)), .load_capacity, .credit_wait(a_wait),
        .out_vc(a_tag), .out_data(a_output), .pmu_events(a_events),
        .credit_fault(a_fault), .allocation_fault(a_alloc), .quiescent(a_idle),
        .occupied(a_occ), .slots_full(a_full), .credit_low(a_low), .credit_high(a_high), .owner_mask(a_owner),
        .reused(a_reused), .released(a_pop), .final_flit(a_final)
    );

    if (!NETWORK) begin : standalone
        wire _unused_link = &{1'b0,a_pop,a_final,a_reused,a_full,ENABLE_CREDIT_CHECK};
        assign mismatch = 0;
        assign link_events = 0;
        assign reject = 0;
        assign link_credits = 0;
        assign link_context = 0;
        assign a_input = in_data;
        assign a_valid = in_valid;
        assign a_vc = in_vc;
        assign a_returns = returns;
        assign uio_out[7:4] = {a_tx,a_accept};
        assign out_vc = a_tag;
        assign out_data = a_output;
        assign pmu_events = a_events;
        assign allocation_sources = {3'b0,a_alloc};
        assign credit_fault = a_fault;
        assign allocation_fault = a_alloc;
        assign quiescent = a_idle;
        assign occupied = 8'(a_occ);
        assign credit_low = a_low;
        assign credit_high = a_high;
        assign owner_mask = a_owner;
        assign credit_wait = a_wait;
    end else begin : network
        if ((B_VCS != 1 && B_VCS != 2) || NUM_VCS != 2 || FIFO_DEPTH != 1 || CREDIT_DEPTH != 2) begin : bad_profile
            initial $fatal(1, "Dual-router TT build requires P6");
        end
        wire [1:0] b_tx, b_tag, b_accept, b_final;
        wire [2*B_VCS-1:0] b_pop, b_wait, b_occ, b_full;
        wire [5:0] b_output;
        wire [4*B_VCS-1:0] b_low, b_high, b_owner;
        wire [13:0] b_events;
        wire b_idle, b_fault, b_alloc, b_reused;
        if (B_VCS == 1) begin : local_vc1
            // The FIFO can replace its head on a pop. Track packet boundaries
            // at acceptance so a payload MSB never looks like a new destination.
            logic [1:0] vc1_left;
            always_ff @(posedge clk) begin
                if (!rst_n) vc1_left <= 0;
                else if (a_accept[0] && in_vc[0])
                    vc1_left <= (|vc1_left) ? vc1_left - 1'b1 : in_data[1:0];
            end
            assign reject[0] = (|uio_in[1:0]) && in_vc[0] && !(|vc1_left) && in_data[2];
            assign reject[1] = (|uio_in[3:2]) && in_vc[1];
        end else begin : all_routes
            assign reject = 0;
        end

        // A.1 -> B.0 and B.0 -> A.1. A link returns a token only
        // when the receiving head leaves its FIFO on a data edge.
        assign a_input = {b_output[2:0],in_data[2:0]};
        assign a_valid = {b_tx[0],in_valid[0]};
        assign a_vc = {b_tag[0],in_vc[0]};
        assign a_returns = {2'(b_pop[0+:B_VCS]),returns[1:0]};
        nf_v2_router #(.ENABLE_CREDIT_REUSE(ENABLE_CREDIT_REUSE), .LINK_DEPTH(LINK_DEPTH), .LINK_VCS(B_VCS), .LINK(2'b01), .NUM_VCS(B_VCS), .FIFO_DEPTH(1),
            .CREDIT_DEPTH(CREDIT_DEPTH), .ENABLE_WRR(0), .ENABLE_QOS(0),
            .ENABLE_AGING(0), .ENABLE_ADAPTIVE(0)) router_b (
            .clk, .rst_n, .pause, .cfg_mode(2'b0), .cfg_high(2'b0),
            .cfg_threshold(3'b0), .cfg_weights({2*B_VCS*2{1'b0}}), .cfg_restart(1'b0),
            .in_data({in_data[5:3],a_output[5:3]}), .in_valid({in_valid[1],a_tx[1]}),
            .in_vc({in_vc[1],a_tag[1]}), .in_accept(b_accept),
            .returns({returns[2+:B_VCS],a_pop[2+:B_VCS]}),
            .capacity, .new_capacity(CW'(requested)), .load_capacity, .credit_wait(b_wait),
            .out_valid(b_tx), .out_vc(b_tag), .out_data(b_output), .pmu_events(b_events),
            .credit_fault(b_fault), .allocation_fault(b_alloc), .quiescent(b_idle),
            .occupied(b_occ), .slots_full(b_full), .credit_low(b_low), .credit_high(b_high), .owner_mask(b_owner),
            .reused(b_reused), .released(b_pop), .final_flit(b_final)
        );
        assign uio_out[7:4] = {b_tx[1],a_tx[0],b_accept[1],a_accept[0]};
        assign out_data = {b_output[5:3],a_output[2:0]};
        assign out_vc = {b_tag[1],a_tag[0]};
        assign quiescent = a_idle && b_idle;
        // No flight register. A send and a pop update both sides at the
        // same edge, including a simultaneous release and replacement.
        for (genvar v=0; v<2; v++) begin : conservation
            if (ENABLE_CREDIT_CHECK && ENABLE_ERROR && v < B_VCS) begin : check_bank
                if (LINK_DEPTH == 1) begin : single
                    assign mismatch[v]   = a_low[4+2*v] == b_occ[v];
                    assign mismatch[2+v] = b_low[2*v] == a_occ[2+v];
                end else begin : pair
                    assign mismatch[v]   = a_low[4+2*v+:2] != {~b_occ[v], b_occ[v] && !b_full[v]};
                    assign mismatch[2+v] = b_low[2*v+:2] != {~a_occ[2+v], a_occ[2+v] && !a_full[2+v]};
                end
            end else begin : absent
                assign mismatch[v] = 0;
                assign mismatch[2+v] = 0;
            end
        end
        assign credit_fault = a_fault || b_fault;
        assign allocation_sources = {b_tx[0] != a_accept[1],a_tx[1] != b_accept[0],b_alloc,a_alloc};
        assign allocation_fault = |allocation_sources;
        // Preserve B2 availability bits. B1[7:6] indicates two tokens free.
        assign occupied = {b_low[1],a_low[5],b_owner[0],b_occ[0],b_occ[B_VCS],a_occ[2:0]};
        assign credit_low = {|b_low[1:0],|a_low[5:4],b_low[2*B_VCS+:2],a_low[3:0]};
        assign credit_high = 0;
        assign owner_mask = {b_owner[3*B_VCS],a_owner[6:4],b_owner[B_VCS],a_owner[2:0]};
        wire link_starved;
        if (SELECTABLE || EXTENDED) begin : bank_groups
            // If a slot is guaranteed, loss to another ordinary grant is
            // contention. External returns still take effect next cycle.
            localparam bit REUSE = ENABLE_CREDIT_REUSE && LINK_DEPTH == 1;
            wire [1:0] ab = a_wait[3:2] & ~({2{REUSE}} & b_pop[1:0]);
            wire [1:0] ba = b_wait[1:0] & ~({2{REUSE}} & a_pop[3:2]);
            assign link_starved = |{ab,ba};
            assign credit_wait = watch_group ? {ab[1],b_wait[3],ba} :
                                               {ab[0],b_wait[2],a_wait[1:0]};
        end else begin : fixed_banks
            assign link_starved = 0;
            assign credit_wait = {a_wait[2],b_wait[B_VCS],a_wait[1:0]};
        end
        if (B_VCS == 2) begin : vc1_diag
            assign link_credits = {b_occ[1],a_occ[3],b_low[7:6],b_low[3:2],a_low[7:6]};
            assign link_context = {3'b0,b_owner[7],b_owner[3],b_owner[1],a_owner[3],b_occ[3]};
        end else begin : no_vc1_diag
            assign link_credits = 0;
            assign link_context = 0;
        end
        // Count endpoint deliveries once. Combine cycle events across nodes.
        wire [1:0] tx = {b_tx[1],a_tx[0]};
        wire [1:0] done = {b_final[1],a_final[0]};
        wire [1:0] tags = {b_tag[1],a_tag[0]};
        wire [1:0] sent0 = tx & ~tags;
        wire [1:0] sent1 = tx & tags;
        wire [5:0] cycle_events = a_events[9:4] | b_events[9:4];
        // Extended PMU selects two independent pulses before summing them.
        assign pmu_events = EXTENDED ? {sent1,sent0,cycle_events,done,tx} :
                            {&sent1,^sent1, &sent0,^sent0,cycle_events, &done,^done, &tx,^tx};
        if (EXTENDED) begin : extended_events
            wire [1:0] sent = {b_tx[0],a_tx[1]};
            wire [1:0] vc = {b_tag[0],a_tag[1]};
            wire [1:0] vc0 = sent & ~vc;
            wire [1:0] vc1 = sent & vc;
            wire [1:0] reuse = {b_reused,a_reused};
            // Each receiving link input can only deliver to its local endpoint.
            wire [1:0] from_link = {|b_pop[1:0],|a_pop[3:2]};
            wire [1:0] nearby = done & ~from_link;
            wire [1:0] remote = done & from_link;
            // Pulse pairs, event 15 at the MSB and 8 at the LSB.
            assign link_events = {remote,nearby,reuse,1'b0,link_starved,vc1,vc0,
                                  1'b0,sent[1], 1'b0,sent[0]};
        end else begin : legacy_events
            assign link_events = 0;
        end
        wire _unused_network = &{1'b0,a_full,b_full,a_reused,b_reused,link_starved,a_high,b_high,a_wait,b_wait,a_events,b_events,
            a_pop,b_pop,a_final,b_final,b_tag,a_tag,a_owner,b_owner,a_low,b_low,
            a_occ,b_occ,returns};
    end
endmodule
