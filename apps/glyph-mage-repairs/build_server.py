"""Run the explicitly authorized incremental build using the established frozen-input recipe."""
from glyph_common import ROOT, module


def main():
    recipe = module('mage_glyph_build', 'apps/glyph-death-strike/build_server.py')
    recipe.ROOT = ROOT
    recipe.main()


if __name__ == '__main__':
    main()
