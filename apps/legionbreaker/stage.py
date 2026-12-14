"""Use the lossless recipient-specific archive writer for the Legionbreaker pair."""
import importlib.util
from pathlib import Path
import sys
from legion_items import append_items

shared = Path(__file__).resolve().parent.parent / 'dragonslayers-edge'
sys.path.insert(0, str(shared))
spec = importlib.util.spec_from_file_location('legionbreaker_item_writer', shared / 'stage.py')
writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writer)

if __name__ == '__main__':
    writer.main(append=append_items, report_name='Legionbreaker_Items.json')
