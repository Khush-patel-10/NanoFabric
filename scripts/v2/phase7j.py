"""Compare the submission against 7I on identical GPIO stimulus, or map P6."""
import argparse
import re
import shutil
import subprocess
import yaml
from run import BUILD, REPORT, ROOT, RTL, TOP, sim

BASE = 'eb547db75199913aa76139097686a345345369dd'
work = BUILD/'phase7j'


def compare(base=BASE, work=work, first_fault=False):
    subprocess.run(['python3', 'scripts/v2/stage.py', '--check'], check=True)
    files = yaml.safe_load((ROOT/'info.yaml').read_text())['project']['source_files']
    rename = re.compile(r'\b(' + '|'.join(f[:-3] for f in files) + r')\b')
    rtl = work/'compare'
    rtl.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(RTL/'nf_v2_config.svh', rtl/'nf_v2_config.svh')
    for f in files:
        old = subprocess.check_output(['git','show',f'{base}:src/{f}'], text=True)
        (rtl/('base_'+f)).write_text(rename.sub(r'base_\1', old))
        if f == 'nf_crossbar.sv':  # run.sim already includes the current crossbar
            assert (ROOT/'rtl'/f).read_bytes() == (ROOT/'src'/f).read_bytes()
            continue
        source = (ROOT/'src'/f).read_text()
        if f == TOP+'.sv':
            # Only the build copy gets an observer. Compare even idle GPIO data.
            source = source.rsplit('endmodule',1)[0] + """
    wire [7:0] old_data, old_flags, old_oe;
    // For new A5/A6 accesses give legacy RTL a side-effect-free A0 read.
    // Cocotb checks the new UO values. Handshake comparison never stops.
    wire new_read = FIRST_TEST && pause && (ui_in == 8'ha5 || ui_in == 8'ha6);
    base_tt_um_nanofabric_v2 baseline (
        .clk, .rst_n, .ena, .ui_in(new_read ? 8'ha0 : ui_in), .uio_in,
        .uo_out(old_data), .uio_out(old_flags), .uio_oe(old_oe)
    );
    always @(posedge clk)
        if ((!new_read && uo_out !== old_data) ||
            {uio_out,uio_oe} !== {old_flags,old_oe})
            $fatal(1, "GPIO mismatch at %0t: %h vs %h", $time,
                   {uo_out,uio_out,uio_oe}, {old_data,old_flags,old_oe});
endmodule
""".replace("FIRST_TEST", "1'b1" if first_fault else "1'b0")
        (rtl/f).write_text(source)
    options = ['RUNTIME=1','PMU=P6','NF_ERROR=1','NF_RES=on','NF_CREDIT=on',
               'NETWORK=1','LINK_DEPTH=1','B_VCS=2','REUSE=1',
               'WATCH_SELECT=1','EXTENDED_PMU=1',f'FIRST_CASES={int(first_fault)}','MODULE=test_network']
    if not sim('P6', work, rtl=rtl, options=options):
        raise RuntimeError(f'Check {work}/run.log')
    for line in (work/'run.log').read_text().splitlines():
        if any(k in line for k in ('sources=(0, 1)', 'seed=', 'TESTS=', 'reuse=', 'watchdog=', 'extended PMU=')):
            print(line.strip())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--synth', action='store_true')
    if parser.parse_args().synth:
        from map import measure
        dest = REPORT/'phase7j'
        dest.mkdir(exist_ok=True, parents=True)
        measure('P6', TOP, label='opt7j', dest=dest,
                overrides='-set NETWORK 1 -set ENABLE_WATCHDOG_SELECT 1 -set ENABLE_EXTENDED_PMU 1')
    else:
        compare()
