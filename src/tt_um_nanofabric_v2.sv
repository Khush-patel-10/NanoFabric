module tt_um_nanofabric_v2 #(parameter int NUM_INPUTS = 2, NUM_OUTPUTS = 2, FLIT_WIDTH = 3, NUM_VCS = 2, FIFO_DEPTH = 1, CREDIT_DEPTH = 2, WEIGHT_WIDTH = 2, AGE_WIDTH = 3, parameter bit ENABLE_WRR = 1, ENABLE_QOS = 1, ENABLE_AGING = 1, ENABLE_ADAPTIVE = 1,
    parameter bit ENABLE_CONFIG = 1, ENABLE_PMU = 1,
    parameter int CYCLE_CNT_WIDTH = 8, EVENT_CNT_WIDTH = 8, NUM_EVENT_CNTS = 2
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
    wire [15:0] pmu_events;
    if (ENABLE_PMU) begin : monitoring
        nf_v2_pmu #(.CYCLE_CNT_WIDTH(CYCLE_CNT_WIDTH), .EVENT_CNT_WIDTH(EVENT_CNT_WIDTH),
                    .NUM_EVENT_CNTS(NUM_EVENT_CNTS)) pmu (
            .clk, .rst_n, .pause, .command(ui_in), .events(pmu_events), .read_data(pmu_data)
        );
    end else begin : no_monitoring
        wire _unused = &{1'b0, pmu_events, CYCLE_CNT_WIDTH, EVENT_CNT_WIDTH, NUM_EVENT_CNTS};
        assign pmu_data = '0;
    end
    // The masked crossbar produces zero whenever management suppresses grants.
    assign uo_out = read_data | pmu_data | data_out;
`ifdef NF_V2_EVAL
    wire _unused_config = &{1'b0, ENABLE_CONFIG};
    assign read_data = '0;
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
            .weights(cfg_weights), .restart(cfg_restart)
        );
    end else begin : fixed_rr
        assign cfg_mode = '0;
        assign cfg_threshold = '0;
        assign cfg_weights = '0;
        assign cfg_restart = 1'b0;
        assign read_data = '0;
    end
`endif
    wire _unused = &{1'b0, ena, uio_in[7:4]};
    wire [1:0] in_valid, in_vc, out_vc;
    wire [5:0] in_data, out_data;
    wire [2*NUM_VCS-1:0] returns;
    assign uio_oe = 8'hf0;
    assign uio_out[3:0] = 0;
    for (genvar i=0; i<2; i++) begin : lane
        wire [1:0] op = uio_in[2*i+:2];
        wire [3:0] symbol = ui_in[4*i+:4];
        assign in_valid[i] = |op;
        assign {in_vc[i], in_data[3*i+:3]} = symbol;
        for (genvar v=0; v<NUM_VCS; v++) begin : bank
            assign returns[i*NUM_VCS+v] = (op == 0) ?
                (!(|symbol[3:2]) && symbol[v]) : op == 2'(2+v);
        end
        assign data_out[4*i+:4] = {out_vc[i], out_data[3*i+:3]};
    end
    nf_v2_router #(.NUM_INPUTS(NUM_INPUTS), .NUM_OUTPUTS(NUM_OUTPUTS),
        .FLIT_WIDTH(FLIT_WIDTH), .NUM_VCS(NUM_VCS), .FIFO_DEPTH(FIFO_DEPTH),
        .CREDIT_DEPTH(CREDIT_DEPTH), .WEIGHT_WIDTH(WEIGHT_WIDTH),
        .ENABLE_WRR(ENABLE_WRR), .ENABLE_QOS(ENABLE_QOS),
        .AGE_WIDTH(AGE_WIDTH), .ENABLE_AGING(ENABLE_AGING),
        .ENABLE_ADAPTIVE(ENABLE_ADAPTIVE)) router (
        .cfg_mode, .cfg_weights, .cfg_threshold, .cfg_restart,
        .clk, .rst_n, .pause, .in_data, .in_valid, .in_vc,
        .in_accept(uio_out[5:4]), .returns, .out_valid(uio_out[7:6]),
        .out_vc, .out_data, .pmu_events
    );
endmodule
