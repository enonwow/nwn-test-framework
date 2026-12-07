"""Fault helper: adds a HAK name to module.ifo of a built test module (Mod_HakList), for the case that a module loads a
HAK the run did not give. Usage: python tests/faults/add_hak.py <test.mod> <hak name>. Only the framework's own
tools/erf.py and tools/gff.py are used; the .id next to the module stays (the build id is not about the HAK list)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import erf  # noqa: E402
import gff  # noqa: E402

IFO = erf.TYPES['ifo']


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    mod = erf.read(argv[1])
    ftype, ifo = gff.parse(mod.find('module', IFO))
    row = ifo.field('Mod_HakList')
    if row is None:
        row = ['Mod_HakList', gff.LIST, []]
        ifo.fields.append(row)
    row[2].insert(0, gff.Struct(8, [['Mod_Hak', gff.EXOSTRING, gff.exostring(argv[2])]]))
    mod.put('module', IFO, gff.dump(ftype, ifo))
    erf.write(argv[1], mod)
    print(f'ADDHAK {argv[2]} -> {argv[1]}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
