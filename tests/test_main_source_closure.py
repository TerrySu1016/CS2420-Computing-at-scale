from validation.prepare_main_confirmation import local_sources
from validation.prepare_phase3 import digest


def test_package_relative_and_child_imports_are_pinned_without_importing_them(tmp_path):
    package = tmp_path / 'ccpack'
    package.mkdir()
    (package / '__init__.py').write_text('from . import core\nraise RuntimeError("Do not execute source during freeze")\n')
    (package / 'core.py').write_text('from .solver import solve\n')
    (package / 'solver.py').write_text('def solve(): pass\n', encoding='utf-8-sig')
    validation = tmp_path / 'validation'
    validation.mkdir()
    (validation / 'entry.py').write_text('import os\nfrom ccpack import core\n')
    sources = local_sources(tmp_path, ['validation/entry.py'])
    expected = [validation / 'entry.py', package / '__init__.py', package / 'core.py', package / 'solver.py']
    assert sources == {str(p.relative_to(tmp_path)): digest(p) for p in expected}
