// Port i occupies nibble i. out_valid marks a committed transmission.
module nanofabric_router (
    input  logic clk, rst_n,
    input  logic [7:0] in_flit,
    input  logic [1:0] in_valid,
    output logic [1:0] in_ready,
    output logic [7:0] out_flit,
    output logic [1:0] out_valid,
    input  logic [1:0] credit_return
);
    localparam int DATA_WIDTH = 4, FIFO_DEPTH = 2, CREDIT_DEPTH = 2;
    logic [1:0] head_valid, pop, request_valid, dest, header, done, available;
    logic [3:0] head [0:1], data [0:1];
    logic [1:0] req [0:1], grant [0:1];

    // A single destination bit partitions the valid heads into disjoint sets.
    assign req[0] = request_valid & ~dest;
    assign req[1] = request_valid &  dest;

    for (genvar i = 0; i < 2; i++) begin : port
        nf_fifo #(.DATA_WIDTH(DATA_WIDTH), .DEPTH(FIFO_DEPTH)) fifo (
            .clk, .rst_n, .in_data(in_flit[4*i +: 4]), .in_valid(in_valid[i]),
            .in_ready(in_ready[i]), .out_data(head[i]), .out_valid(head_valid[i]),
            .out_ready(pop[i])
        );

        nf_packet_ctrl packet (
            .clk, .rst_n, .in_flit(head[i]), .in_valid(head_valid[i]), .in_ready(pop[i]),
            .out_flit(data[i]), .out_valid(request_valid[i]),
            .out_ready((grant[0][i] && out_valid[0]) || (grant[1][i] && out_valid[1])),
            .dest(dest[i]), .is_header(header[i]), .packet_done(done[i])
        );

        nf_arbiter arbiter (
            .clk, .rst_n, .req(req[i]), .is_header(header), .packet_done(done),
            .out_ready(available[i]), .grant(grant[i])
        );

        nf_credit_ctrl #(.CREDIT_DEPTH(CREDIT_DEPTH)) credits (
            .clk, .rst_n, .tx_req(|grant[i]), .credit_return(credit_return[i]),
            .credit_available(available[i]), .tx_accept(out_valid[i])
        );
    end

    nf_crossbar #(.DATA_WIDTH(DATA_WIDTH)) crossbar (
        .in0_flit(data[0]), .in1_flit(data[1]),
        .out0_sel(grant[0]), .out1_sel(grant[1]),
        .out0_flit(out_flit[3:0]), .out1_flit(out_flit[7:4])
    );
endmodule
