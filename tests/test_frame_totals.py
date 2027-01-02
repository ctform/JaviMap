import unittest
from pathlib import Path
from lupa import LuaRuntime

class FrameTotalsTests(unittest.TestCase):
    def test_each_frame_advances_one_category_and_resets_on_load(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        path = Path("src/lua/random-event-tracker/auto_progress.lua")
        lua.globals().adapter = lua.execute(path.read_text(encoding="utf-8-sig"))
        lua.execute("""
          calls=0
          api={native_id=function() return 1 end, native=function(name)
            calls=calls+1
            return name:find('NUM_FOUND') and 1 or 99
          end}
          local totals=adapter.new_category_totals(api)
          totals:poll(true,'A',0)
          assert(totals:get('cocaine-flamingo') and not totals:get('gold-doubloon'))
          totals:poll(true,'A',16)
          totals:poll(true,'A',32)
          assert(totals:get('gold-doubloon'))
          totals:poll(true,'A',48)
          assert(totals:get('meteorite') and calls==10)
          totals:poll(false,'A',64)
          assert(not totals:get('gold-doubloon'))
          totals:poll(true,'B',80)
          assert(not totals:get('gold-doubloon'))
        """)
