import unittest
from pathlib import Path
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1] / 'src/lua/random-event-tracker'

class BulkDoubloonPreviewTests(unittest.TestCase):
    def test_bulk_requires_explicit_gold_only_opt_in(self):
        lua = LuaRuntime()
        lua.globals().adapter = lua.execute((ROOT / 'auto_progress.lua').read_text(encoding='utf-8-sig'))
        lua.execute('''
          local map={categories={},style_candidates={}}
          local known={}
          local opts={schema=1,enabled=true,story_mode_confirmed=true,build_confirmed='1.0.2.1',items={}}
          for i=1,4 do
            local id='mk_'..i; known[id]='gold-doubloon'
            opts.items[i]={id=id,group='gold-doubloon',key=string.format('0x%08x',i),x=i,y=0,z=0}
          end
          assert(not adapter.prepare_item_preview(map,opts,known))
          opts.bulk_doubloons=true
          local result, items=adapter.prepare_item_preview(map,opts,known)
          assert(result and #items==4)
          opts.items[4].group='meteorite'; known.mk_4='meteorite'
          assert(not adapter.prepare_item_preview(map,opts,known))
          opts.items[4].group='gold-doubloon'; known.mk_4='gold-doubloon'
          opts.items[4].key=opts.items[1].key
          assert(not adapter.prepare_item_preview(map,opts,known))
        ''')
