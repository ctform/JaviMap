import unittest
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker"


class ItemPreviewTests(unittest.TestCase):
    def test_bounded_preview_checks_groups_and_duplicates(self):
        lua = LuaRuntime()
        lua.globals().adapter = lua.execute((ROOT / "auto_progress.lua").read_text(encoding="utf-8-sig"))
        lua.execute("""
          local cfg={categories={['underwater-discovery']={provider='collectable_key',
            entries={u={key='0x12345678'}}}}, style_candidates={}}
          local known={u='underwater-discovery',m='meteorite'}
          local opts={schema=1,enabled=true,story_mode_confirmed=true,build_confirmed='1.0.2.1',
            items={{id='u',group='underwater-discovery',key='0x12345678',x=1,y=2,z=-30},
                   {id='m',group='meteorite',key='0x87654321',x=3,y=4,z=5}}}
          local updated, items=adapter.prepare_item_preview(cfg,opts,known)
          assert(updated and #items==2 and cfg.categories['underwater-discovery'].entries.u)
          assert(not updated.categories['underwater-discovery'].entries.u)
          opts.items[2].key='0x12345678'
          assert(not adapter.prepare_item_preview(cfg,opts,known))
          opts.items[2].key='0x87654321'; opts.items[2].group='gold-doubloon'
          assert(not adapter.prepare_item_preview(cfg,opts,known))
          opts.items[2].group='meteorite'; opts.enabled=false
          assert(not adapter.prepare_item_preview(cfg,opts,known))
        """)
