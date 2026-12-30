module nf_v2_router #(parameter int NUM_INPUTS = 2, NUM_OUTPUTS = 2, FLIT_WIDTH = 3, NUM_VCS = 2, FIFO_DEPTH = 1, CREDIT_DEPTH = 2, WEIGHT_WIDTH = 2, AGE_WIDTH = 3, parameter bit ENABLE_WRR = 1, ENABLE_QOS = 1, ENABLE_AGING = 1, ENABLE_ADAPTIVE = 1,
    // Both cores use the same LINK_DEPTH for receive slots and transmit tokens.
    parameter int LINK_DEPTH = 1, LINK_VCS = 1,
    parameter bit ENABLE_CREDIT_REUSE = 0,
    parameter logic [1:0] LINK = 0) (
    input logic clk, rst_n, pause,
    input logic [1:0] cfg_mode,
    input logic [1:0] cfg_high,
    input logic [AGE_WIDTH-1:0] cfg_threshold,
    input logic [NUM_INPUTS*NUM_VCS*WEIGHT_WIDTH-1:0] cfg_weights,
    input logic cfg_restart,
    input logic [NUM_INPUTS*FLIT_WIDTH-1:0] in_data,
    input logic [NUM_INPUTS-1:0] in_valid, in_vc,
    output logic [NUM_INPUTS-1:0] in_accept,
    input logic [NUM_OUTPUTS*NUM_VCS-1:0] returns,
    input logic [$clog2(CREDIT_DEPTH+1)-1:0] capacity, new_capacity,
    input logic load_capacity,
    output wire [NUM_OUTPUTS*NUM_VCS-1:0] credit_wait,
    output logic [NUM_OUTPUTS-1:0] out_valid, out_vc,
    output logic [NUM_OUTPUTS*FLIT_WIDTH-1:0] out_data,
    output wire [13:0] pmu_events,
    output wire reused,
    output wire [NUM_INPUTS*NUM_VCS-1:0] released,
    output wire [1:0] final_flit,
    output wire credit_fault, allocation_fault, quiescent,
    output wire [NUM_INPUTS*NUM_VCS-1:0] occupied, slots_full,
    output wire [2*NUM_OUTPUTS*NUM_VCS-1:0] credit_low, credit_high, owner_mask
);
    localparam int V = NUM_VCS, W = FLIT_WIDTH;
    localparam int N = NUM_INPUTS*V, B = NUM_OUTPUTS*V;
    localparam int QW = $clog2(N);
    localparam int DW = $clog2(NUM_OUTPUTS), LW = W-DW;
    localparam int VW = V > 1 ? $clog2(V) : 1;
    // Only one-bit destination and VC fields are supported on this link.
    if (NUM_INPUTS != 2 || NUM_OUTPUTS != 2 || W != 3 || (V != 1 && V != 2)
        || LINK_VCS < 1 || LINK_VCS > V
        || (LINK_DEPTH != 1 && LINK_DEPTH != 2)
        || WEIGHT_WIDTH < 1 || WEIGHT_WIDTH > 4 || AGE_WIDTH < 1
        || !((FIFO_DEPTH >= 1 && FIFO_DEPTH <= 4) || FIFO_DEPTH == 8)
        || !((CREDIT_DEPTH >= 1 && CREDIT_DEPTH <= 4) || CREDIT_DEPTH == 8)) begin : bad
        initial $fatal(1, "Illegal NanoFabric V2 configuration");
    end

    wire run = rst_n && !pause;
    logic [N-1:0] valid, active, dest, eligible, first, compatible, second, pop, accepted;
    logic [W-1:0] head [0:N-1];
    logic [QW-1:0] cursor;
    logic [B-1:0] available, debit, reserve_credit;
    wire [B-1:0] excess, outstanding;
    assign occupied = valid;
    // A return is irrevocable before either router grants a replacement.
    // Only link-input releases leave this core. No refill can release one.
    wire [N-1:0] ordinary = first | second;
    wire [N-1:0] refill;
    assign released = ordinary;
    // Active packet contexts also represent output reservations across gaps.
    assign quiescent = !(|valid || |active || |outstanding);
    wire [V-1:0] double_owner;
    wire [NUM_INPUTS-1:0] double_grant;
    logic [N-1:0] urgent, congested, spare;
    wire [N-1:0] last, credited, requesting;
    wire [NUM_INPUTS-1:0] completed, vc0_sent, vc1_sent;
    logic [N*AGE_WIDTH-1:0] ages;
    // A paused commit clears state at the edge, but cannot grant traffic.
    // Only a concurrent data-cycle restart needs a combinational bypass.
    wire restart_now = cfg_restart && !pause;
    wire adaptive = ENABLE_ADAPTIVE && cfg_mode == 2'b11;
    wire qos = ENABLE_QOS && V == 2 && cfg_mode == 2'b10;
    // In a dual-link network a secondary grant also spends a VC turn.
    // Rank each input's preferred eligible VC, then rotate physical inputs.
    wire link_rr = LINK != 0 && LINK_VCS == 2 && cfg_mode == 0;
    logic [NUM_INPUTS-1:0] vc_turn;
    logic [NUM_INPUTS-1:0] select_src [0:NUM_OUTPUTS-1];
    logic [W+VW-1:0] src [0:NUM_INPUTS-1], sink [0:NUM_OUTPUTS-1];

    for (genvar q=0; q<N; q++) begin : queue
        localparam int I = q/V, VC = q%V, PEER = (1-I)*V+VC;
        logic [LW-1:0] remaining;
        logic saved, ready, full;
        // A link input always exits locally, independent of the VC tag.
        localparam bit UNUSED = LINK[I] && VC >= LINK_VCS;
        localparam int SLOTS = LINK[I] && !UNUSED ? LINK_DEPTH : FIFO_DEPTH;
        wire offer = !UNUSED && run && in_valid[I] && in_vc[I] == VW'(VC);
        nf_v2_fifo #(.WIDTH(W), .DEPTH(SLOTS)) fifo (
            .clk, .rst_n, .data(in_data[I*W+:W]), .offer, .pop(pop[q]),
            .ready, .full, .valid(valid[q]), .head(head[q])
        );
        assign slots_full[q] = full;
        assign accepted[q] = offer && ready;
        assign active[q] = |remaining;
        // Source-indexed ownership: valid below, saved output above.
        assign owner_mask[q] = active[q];
        assign owner_mask[N+q] = active[q] && dest[q];
        assign dest[q] = LINK[I] ? DW'(1-I) :
                         (VC >= LINK_VCS && LINK != 0) ? DW'(I) :
                         active[q] ? saved : head[q][W-1];
        // A nonzero peer context reserves its (destination, VC) even in a gap.
        wire reserved = active[PEER] && dest[PEER] == dest[q];
        assign credited[q] = dest[q] ? available[V+VC] : available[VC];
        assign requesting[q] = valid[q] && !reserved;
        assign eligible[q] = run && requesting[q] && credited[q];
        assign last[q] = active[q] ? remaining == LW'(1) : head[q][LW-1:0] == 0;
        assign congested[q] = adaptive && SLOTS > 1 && full;
        assign spare[q] = adaptive && (dest[q] ? reserve_credit[V+VC] : reserve_credit[VC]);
        wire promoted;
        if (ENABLE_ADAPTIVE && ENABLE_AGING) begin : aging
            logic [AGE_WIDTH-1:0] age;
            wire [AGE_WIDTH-1:0] prior = restart_now ? '0 : age;
            assign ages[q*AGE_WIDTH+:AGE_WIDTH] = age;
            assign promoted = adaptive && prior >= cfg_threshold;
            // Count waiting data edges even during ownership and credit stalls.
            always_ff @(posedge clk) begin
                if (!rst_n || !adaptive || !valid[q] || pop[q]) age <= '0;
                else if (!pause) age <= (&prior) ? prior : prior + 1'b1;
                else if (cfg_restart) age <= '0;
            end
        end else begin : no_aging
            assign ages[q*AGE_WIDTH+:AGE_WIDTH] = '0;
            assign promoted = 1'b0;
        end
        wire preferred = vc_turn[I] == VW'(VC) || !(&eligible[I*V+:V]);
        assign urgent[q] = promoted || (qos && cfg_high[VC]) || (link_rr && preferred);
        always_ff @(posedge clk) begin
            if (!rst_n) begin
                remaining <= '0;
                saved <= 1'b0;
            end else if (pop[q]) begin
                if (!active[q]) begin
                    saved <= head[q][W-1];
                    remaining <= head[q][LW-1:0];
                end else remaining <= remaining - 1'b1;
            end
        end
    end

    wire _unused_age = &{1'b0, ages, restart_now, cfg_threshold, cfg_high};
    nf_v2_rr #(.N(N)) primary_rr (.requests(eligible), .urgent, .congested, .spare, .cursor, .winner(first));
    wire first_dest = |(first & dest);
    for (genvar q=0; q<N; q++) begin : filter
        assign compatible[q] = eligible[q] && !(|first[(q/V)*V+:V])
                               && dest[q] != first_dest;
    end
    logic [QW-1:0] secondary_cursor;
    // A primary grant leaves at most one input with compatible VCs.
    // A circular scan selects the odd VC first only if it starts there.
    if (V == 2) begin : secondary_pair
        for (genvar i=0; i<NUM_INPUTS; i++) begin : input_pair
            localparam int Q = i*V;
            wire [1:0] pair = compatible[Q+:V];
            wire odd_first = secondary_cursor == QW'(Q+1);
            // When both candidates qualify, the first nonempty rank wins.
            wire odd_wins = (|urgent[Q+:V]) ? urgent[Q+1] && (!urgent[Q] || odd_first) :
                            (|congested[Q+:V]) ? congested[Q+1] && (!congested[Q] || odd_first) :
                            spare[Q] == spare[Q+1] ? odd_first : spare[Q+1];
            assign second[Q]   = pair[0] && (!pair[1] || !odd_wins);
            assign second[Q+1] = pair[1] && (!pair[0] || odd_wins);
        end
    end else begin : secondary_single
        assign second = compatible;
        wire _unused_cursor = &{1'b0,secondary_cursor};
    end
    // The opposite endpoint is the only input that can transmit on
    // link D. The link input always goes local, so this single busy
    // check protects both the physical input and the link output.
    for (genvar q=0; q<N; q++) begin : replacement
        localparam int I = q/V, D = 1-I, K = D*V + q%V;
        if (ENABLE_CREDIT_REUSE && LINK[D] && LINK_DEPTH == 1 && q%V < LINK_VCS) begin : enabled
            // The receiver can pop only one VC on this input per edge.
            assign refill[q] = run && requesting[q] && dest[q] == DW'(D) &&
                               !(|ordinary[I*V+:V]) && !available[K] && returns[K];
        end else begin : disabled
            assign refill[q] = 1'b0;
        end
    end
    assign pop = ordinary | refill;
    assign reused = |refill;
    // Ownership persists across empty FIFO gaps. Contending headers are legal.
    for (genvar v=0; v<V; v++) begin : ownership_check
        assign double_owner[v] = active[v] && active[V+v] && dest[v] == dest[V+v];
    end
    assign allocation_fault = (|double_owner) || (|double_grant)
                            || (|(second & (first_dest ? dest : ~dest)));
    assign credit_fault = |excess;

    // Only primary service spends primary quota. The cursor identifies the current
    // turn, so a skipped owner needs no separate ID or per-queue debt.
    logic repeat_turn;
    if (ENABLE_WRR) begin : weighted
        logic [WEIGHT_WIDTH-1:0] left, extra;
        wire wrr = cfg_mode == 2'b01;
        wire resume_turn = !restart_now && (|left) && first[cursor];
        always_comb begin
            extra = '0;
            for (int q=0; q<N; q++)
                if (first[q]) extra = cfg_weights[q*WEIGHT_WIDTH+:WEIGHT_WIDTH];
        end
        wire [WEIGHT_WIDTH-1:0] next_left = resume_turn ? left - 1'b1 : extra;
        assign repeat_turn = wrr && (|next_left);
        always_ff @(posedge clk) begin
            if (!rst_n || !wrr) left <= '0;
            else if (|first) left <= next_left;
            else if (cfg_restart) left <= '0;
        end
    end else begin : plain
        wire _unused = &{1'b0, cfg_weights, cfg_restart};
        assign repeat_turn = 1'b0;
    end
    // Secondary opportunities always belong to the other physical input.
    // Keep a local VC turn per input, sharing the decrementer and weight mux.
    if (ENABLE_WRR && V == 2) begin : partner
        logic [NUM_INPUTS-1:0] preferred;
        logic [WEIGHT_WIDTH-1:0] budget [0:NUM_INPUTS-1];
        wire wrr = cfg_mode == 2'b01;
        wire lane = |first[0+:V];
        assign secondary_cursor = wrr ? {lane,preferred[lane]} : cursor;
        wire vc = second[1] || second[V+1];
        wire [WEIGHT_WIDTH-1:0] left = budget[lane];
        wire resume_turn = !restart_now && (|left) && vc == preferred[lane];
        logic [WEIGHT_WIDTH-1:0] extra;
        always_comb begin
            extra = '0;
            for (int q=0; q<N; q++)
                if (second[q]) extra = cfg_weights[q*WEIGHT_WIDTH+:WEIGHT_WIDTH];
        end
        wire [WEIGHT_WIDTH-1:0] after = resume_turn ? left - 1'b1 : extra;
        for (genvar i=0; i<NUM_INPUTS; i++) begin : turn
            always_ff @(posedge clk) begin
                if (!rst_n || !wrr) begin
                    preferred[i] <= 1'b0;
                    budget[i] <= '0;
                end else if (|second[i*V+:V]) begin
                    preferred[i] <= (|after) ? vc : !vc;
                    budget[i] <= after;
                end else if (cfg_restart) budget[i] <= '0;
            end
        end
    end else begin : no_partner_quota
        assign secondary_cursor = cursor;
    end
    always_ff @(posedge clk) begin
        if (!rst_n) cursor <= '0;
        else for (int q=0; q<N; q++)
            if (first[q]) cursor <= link_rr ? QW'((1-q/V)*V) :
                                     repeat_turn ? QW'(q) : QW'((q+1)%N);
    end

    for (genvar i=0; i<NUM_INPUTS; i++) begin : input_port
        if (LINK != 0 && LINK_VCS == 2) begin : link_turn
            always_ff @(posedge clk) begin
                if (!rst_n) vc_turn[i] <= 0;
                else if (|pop[i*V+:V]) vc_turn[i] <= pop[i*V];
            end
        end else begin : no_link_turn
            assign vc_turn[i] = 0;
        end
        assign double_grant[i] = (|first[i*V+:V]) && (|second[i*V+:V]);
        assign in_accept[i] = |accepted[i*V+:V];
        assign completed[i] = |(pop[i*V+:V] & last[i*V+:V]);
        assign vc0_sent[i] = pop[i*V];
        assign vc1_sent[i] = V == 2 && pop[i*V+V-1];
        if (V == 1) begin : single
            assign src[i] = {1'b0, head[i]};
        end else begin : dual
            assign src[i] = pop[i*V+1] ? {1'b1,head[i*V+1]} : {1'b0,head[i*V]};
        end
    end
    for (genvar d=0; d<NUM_OUTPUTS; d++) begin : output_port
        wire [N-1:0] hits = pop & (d == 1 ? dest : ~dest);
        for (genvar i=0; i<NUM_INPUTS; i++) begin : route
            assign select_src[d][i] = |hits[i*V+:V];
        end
        assign out_valid[d] = |hits;
        assign final_flit[d] = |(hits & last);
        assign {out_vc[d],out_data[d*W+:W]} = sink[d];
        for (genvar v=0; v<V; v++) begin : bank
            localparam int K = d*V+v;
            localparam int LIMIT = LINK[d] ? LINK_DEPTH : CREDIT_DEPTH;
            localparam int WIDTH = $clog2(LIMIT+1);
            logic [WIDTH-1:0] free_count;
            assign outstanding[K] = free_count != (LINK[d] ? WIDTH'(LIMIT) : WIDTH'(capacity));
            // A competing header behind an existing reservation cannot
            // start this timer. A missing owner payload cannot start it either.
            assign credit_wait[K] = !available[K] && !debit[K] &&
                ((requesting[v] && dest[v] == DW'(d)) ||
                 (requesting[V+v] && dest[V+v] == DW'(d)));
            wire give = run && returns[K] && outstanding[K];
            assign excess[K] = run && returns[K] && !outstanding[K];
            assign credit_low[2*K+:2] = 2'(free_count);
            assign credit_high[2*K+:2] = 2'(4'(free_count) >> 2);
            assign debit[K] = hits[v] || hits[V+v];
            assign available[K] = |free_count;
            assign reserve_credit[K] = LIMIT > 1 && free_count > WIDTH'(1);
            always_ff @(posedge clk) begin
                if (!rst_n) free_count <= WIDTH'(LIMIT);
                else if (!LINK[d] && load_capacity) free_count <= WIDTH'(new_capacity);
                else if (debit[K] && !give) free_count <= free_count - 1'b1;
                else if (give && !debit[K]) free_count <= free_count + 1'b1;
            end
        end
    end
    // Two-bit increments shared by all counters. Sample only on data edges.
    function automatic [1:0] count_pair(input logic [1:0] pair);
        count_pair = {&pair, ^pair};
    endfunction
    assign pmu_events = {count_pair(vc1_sent), count_pair(vc0_sent),
                         1'b0, |(valid & ~credited & ~refill),
                         1'b0, |(valid & ~pop),
                         1'b0, |(eligible & ~pop),
                         count_pair(completed), count_pair(out_valid)};

    nf_crossbar #(.DATA_WIDTH(W+VW)) crossbar (
        .in0_flit(src[0]), .in1_flit(src[1]),
        .out0_sel(select_src[0]), .out1_sel(select_src[1]),
        .out0_flit(sink[0]), .out1_flit(sink[1])
    );
endmodule
