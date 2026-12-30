"""GPIO comparison to the pinned 7J submission and independent wrapper map."""
import argparse
from phase7j import compare
from run import BUILD, REPORT, TOP

BASE_J = '87c16e283911f19cb62c57b332810563586377b1'


def run_phase(phase):
    parser = argparse.ArgumentParser()
    parser.add_argument('--synth', action='store_true')
    if parser.parse_args().synth:
        from map import measure
        dest = REPORT/phase
        dest.mkdir(exist_ok=True, parents=True)
        measure('P6', TOP, label=phase, dest=dest,
                overrides='-set NETWORK 1 -set ENABLE_WATCHDOG_SELECT 1 -set ENABLE_EXTENDED_PMU 1')
    else:
        compare(BASE_J, BUILD/phase, first_fault=phase=='phase7l')


if __name__ == '__main__':
    run_phase('phase7k')
