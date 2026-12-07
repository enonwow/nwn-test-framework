"""A tiny synthetic module for the tool tests (no game files needed)."""
import json
import struct
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / 'tests' / 'fixtures'
sys.path.insert(0, str(ROOT / 'tools'))
import erf  # noqa: E402
import gff  # noqa: E402


def module_ifo(on_enter='orig_enter'):
    """module.ifo with a name, a client-enter handler, a list and a nested struct."""
    top = gff.Struct(0xFFFFFFFF, [
        ['Mod_Name', 12, struct.pack('<III', 8 + 4 + 4 + 5, 0xFFFFFFFF, 1) + struct.pack('<II', 0, 5) + b'synth'],
        ['Mod_OnClientEntr', gff.RESREF, bytes([len(on_enter)]) + on_enter.encode('ascii')],
        ['Mod_Tag', gff.EXOSTRING, gff.exostring('SYNTH')],
        ['Mod_MinPerHour', 0, struct.pack('<I', 2)],
        ['Mod_HakList', gff.LIST, [gff.Struct(8, [['Mod_Hak', gff.EXOSTRING, gff.exostring('h1')]]),
                                   gff.Struct(8, [['Mod_Hak', gff.EXOSTRING, gff.exostring('h2')]])]],
        ['Mod_Inner', gff.STRUCT, gff.Struct(3, [['A', 5, struct.pack('<i', -7)], ['B', 7, struct.pack('<q', 1 << 40)]])],
    ])
    return gff.dump(b'IFO ', top)


def make_module(folder, on_enter='orig_enter'):
    """Writes <folder>/synth.mod and returns its path."""
    mod = erf.Erf(b'MOD ')
    mod.put('module', erf.TYPES['ifo'], module_ifo(on_enter))
    if on_enter:
        mod.put(on_enter, erf.TYPES['nss'], b'void main() { }\n')
    path = Path(folder) / 'synth.mod'
    erf.write(path, mod)
    return path


def write_config(folder, compiler):
    path = Path(folder) / 'nwntf.json'
    game = str(Path(folder) / 'game')   # apart from profiles_dir and runs_dir (tools/config.py dirs_problem)
    path.write_text(json.dumps({'nwn_root': game, 'nwn_home': game, 'script_compiler': str(compiler),
                                'test_monitor': 'primary', 'qualified_exe_sha256': [],
                                'profiles_dir': 'profiles', 'runs_dir': 'runs'}), encoding='utf-8')
    return path


def tmpdir():
    return Path(tempfile.mkdtemp(prefix='nwntf_'))
