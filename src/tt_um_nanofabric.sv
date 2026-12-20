module tt_um_nanofabric (
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input  wire ena,
    input  wire clk,
    input  wire rst_n
);
    // The Tiny Tapeout harness selects the design. ena is not a clock enable.
    wire _unused = &{1'b0, ena, uio_in[7:4]};
    assign uio_oe = 8'hf0;
    assign uio_out[3:0] = 4'b0;

    nanofabric_router router (
        .clk, .rst_n, .in_flit(ui_in), .in_valid(uio_in[1:0]),
        .credit_return(uio_in[3:2]), .in_ready(uio_out[5:4]),
        .out_flit(uo_out), .out_valid(uio_out[7:6])
    );
endmodule
