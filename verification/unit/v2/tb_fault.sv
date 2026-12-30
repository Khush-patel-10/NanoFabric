// Simulation only. Corrupt one registered side of each internal bank.
// While paused, no normal send or pop can mask the injected inconsistency.
module tb_fault;
    bit clk, rst_n;
    logic [7:0] ui_in;
    wire [7:0] status, disabled;
    tt_um_nanofabric_v2 dut (.clk, .rst_n, .ena(1'b1), .ui_in, .uio_in(8'b0),
        .uo_out(status), .uio_out(), .uio_oe());
    tt_um_nanofabric_v2 #(.ENABLE_CREDIT_CHECK(0), .ENABLE_FIRST_FAULT(0)) legacy (
        .clk, .rst_n, .ena(1'b1), .ui_in, .uio_in(8'b0),
        .uo_out(disabled), .uio_out(), .uio_oe());

    task automatic cmd(input byte op, input byte expected=0, input byte old=0);
        ui_in = op;
        #10;
        if (status !== expected || disabled !== old)
            $fatal(1, "UI %h got %h/%h expected %h/%h", op,status,disabled,expected,old);
        clk = 1;
        #10;
        clk = 0;
    endtask

    task automatic start_test;
        rst_n = 0;
        cmd('ha0);
        rst_n = 1;
        cmd('ha0);
        cmd('h95);
        cmd('hc7);
        cmd('h92);
    endtask

    // Two faulty edges, including a simultaneous clear. Repeated reads
    // must retain status after the underlying state is restored.
`define CORRUPT(PATH,VALUE,CODE) \
    start_test(); \
    force dut.PATH = VALUE; \
    force legacy.PATH = VALUE; \
    cmd('ha1); \
    cmd('h93); \
    force dut.PATH = !VALUE; \
    force legacy.PATH = !VALUE; \
    cmd('h99,2); \
    cmd('ha0,'h40); \
    cmd('ha5,CODE); \
    cmd('ha0,'h40,4); \
    cmd('ha1); \
    cmd('ha0); \
    release dut.PATH; \
    release legacy.PATH;

`define ALLOCATION(PATH,VALUE,CODE) \
    start_test(); \
    force dut.PATH = VALUE; \
    cmd('ha6); \
    release dut.PATH; \
    cmd('ha5,CODE); \
    cmd('ha0,16,4);

    initial begin
        `CORRUPT(router.output_port[1].bank[0].free_count,1'b0,8'h90)
        `CORRUPT(router.output_port[1].bank[1].free_count,1'b0,8'h91)
        `CORRUPT(network.router_b.output_port[0].bank[0].free_count,1'b0,8'h92)
        `CORRUPT(network.router_b.output_port[0].bank[1].free_count,1'b0,8'h93)
        `CORRUPT(network.router_b.queue[0].fifo.count,1'b1,8'h90)
        `CORRUPT(network.router_b.queue[1].fifo.count,1'b1,8'h91)
        `CORRUPT(router.queue[2].fifo.count,1'b1,8'h92)
        `CORRUPT(router.queue[3].fifo.count,1'b1,8'h93)
        `ALLOCATION(a_alloc,1'b1,8'h94)
        `ALLOCATION(network.b_alloc,1'b1,8'h95)
        `ALLOCATION(network.b_accept,2'b01,8'h96)
        `ALLOCATION(a_accept,2'b10,8'h97)
        start_test();
        force dut.a_alloc = 1;
        force dut.router.output_port[1].bank[1].free_count = 0;
        cmd('ha6);
        cmd('ha5,'h91);
        cmd('ha0,'h50,4);
        release dut.a_alloc;
        release dut.router.output_port[1].bank[1].free_count;
        $display("PASS: four banks, both polarities, four allocation sources, priority, PMU and disabled features");
        $finish;
    end
endmodule
