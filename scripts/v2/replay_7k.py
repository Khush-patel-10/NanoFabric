"""Replay the 7K failure window with Yosys four-state sim and SG13G2 Liberty."""
from pathlib import Path
import subprocess
import sys
import tempfile

TOP = 'tt_um_nanofabric_v2'
LIB = Path('.eda/pdks/ihp-sg13g2/libs.ref/sg13g2_stdcell/lib/sg13g2_stdcell_typ_1p20V_25C.lib')
N = 200  # through the 00, 05 and 0D watchdog reads


def samples(path, pins, period):
    """Sample settled pre-edge pins from Icarus tb or Yosys replay VCD."""
    ids, state = {}, {}
    level = 0
    # Icarus rises halfway into each 20 ns cycle, Yosys at its end.
    edge = period//2 if period==20000 else period
    with path.open() as stream:
        for line in stream:
            if line.startswith('$scope'):
                level += 1
            elif line.startswith('$upscope'):
                level -= 1
            elif line.startswith('$var') and level == 1:
                _, _, size, key, name, *_ = line.split()
                if name in pins:
                    ids[key] = name, int(size)
            elif line.startswith('#'):
                new = int(line[1:])
                if new >= edge:
                    yield tuple(state[n] for n in pins)
                    edge += period
                    if edge > N*period:
                        return
            elif line[0] in '01xzb':
                val, key = line[1:].split() if line[0]=='b' else (line[0],line[1:].strip())
                if key in ids:
                    name, size = ids[key]
                    state[name] = val.rjust(size, val[0] if val[0] in 'xz' else '0')


def replay(reference, netlist):
    # The 7J and 7K tests first differ after this window.
    vectors = list(samples(reference, ['rst_n','ui_in','uio_in','uo_out','uio_out','uio_oe'], 20000))
    assert len(vectors) == N and vectors[166][1] == '10000101'
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/'stim.mem').write_text(''.join(''.join(v[:3])+'\n' for v in vectors))
        (work/'replay.sv').write_text(f"""
module replay(input clk,output [7:0] data,outputs,oe);
    reg [16:0] stim [0:{N-1}];
    reg [7:0] cycle=0;
    initial $readmemb("stim.mem",stim);
    always @(posedge clk) cycle <= cycle+1;
    wire [16:0] pins = stim[cycle];
    {TOP} dut(.clk(clk),.rst_n(pins[16]),.ui_in(pins[15:8]),.uio_in(pins[7:0]),
              .ena(1'b1),.uo_out(data),.uio_out(outputs),.uio_oe(oe));
endmodule
""")
        if netlist.is_dir():
            read = 'read_verilog -sv ' + ' '.join(str(netlist/f) for f in
                ('nf_crossbar.sv','nf_v2_fifo.sv','nf_v2_rr.sv','nf_v2_config.sv',
                 'nf_v2_pmu.sv','nf_v2_router.sv',TOP+'.sv'))
        else:
            read = ('read_json ' if netlist.suffix=='.json' else 'read_verilog ') + str(netlist)
        flow = f'''{read};
            read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch {LIB.resolve()};
            read_verilog -sv replay.sv; hierarchy -check -top replay; proc; flatten;
            sim -clock clk -n {N} -q -vcd result.vcd'''
        subprocess.run(['yosys','-q','-p',flow],cwd=work,check=True)
        observed = list(samples(work/'result.vcd', ['data','outputs','oe'],10))
    assert len(observed) == N
    for i,(v,actual) in enumerate(zip(vectors,observed)):
        if any(set(bits)-set('01') for bits in actual) or actual != v[3:]:
            raise AssertionError(f'{20*i+10} ns UI={v[1]} expected {v[3:]}, got {actual}')
    print('PASS',netlist.name,N,'samples, watchdog reads',
          [int(a[0],2) for v,a in zip(vectors,observed) if v[1:3]==('10000101','00000000')])


if __name__ == '__main__':
    replay(Path(sys.argv[1]), Path(sys.argv[2]).resolve())
