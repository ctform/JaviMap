import unittest
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker"


class SharedVictorTests(unittest.TestCase):
    def test_shared_count_requires_two_and_handles_unknown(self):
        lua = LuaRuntime()
        lua.globals().adapter = lua.execute((ROOT / "auto_progress.lua").read_text(encoding="utf-8-sig"))
        lua.execute("""
          local data={build='1.0.2.1',cards={['card-los-santos-corkers']={
            mk_sb1fhd3n='0xd4fbc37a',other='0x12345678'}},styles={},variants={},
            links={},weapon_names={},weapon_discovery={}}
          local cfg=assert(adapter.bundled(data))
          local known={mk_sb1fhd3n='card-los-santos-corkers',
            mk_n617e2xa='card-los-santos-corkers',other='card-los-santos-corkers'}
          local count=0
          local api={native_id=function() return 1 end,
            native=function(_,key) if key==tonumber('0xd4fbc37a') then return count end return 1 end}
          local batch=assert(adapter.new_categories(cfg,known,api,true))
          local function sweep()
            batch:restart_sweep()
            batch:step_burst(true,16,'save')
          end
          sweep()
          assert(batch:done('mk_sb1fhd3n')==false and batch:done('mk_n617e2xa')==false)
          count=1; sweep()
          assert(batch:done('mk_sb1fhd3n')==false and batch:done('mk_n617e2xa')==false)
          assert(batch:done('other')==true)
          count=2; sweep()
          assert(batch:done('mk_sb1fhd3n')==true and batch:done('mk_n617e2xa')==true)
          count=nil; sweep()
          assert(batch:done('mk_sb1fhd3n')==nil and batch:done('mk_n617e2xa')==nil)
          batch:step_burst(false,16,'new')
          assert(batch:done('mk_sb1fhd3n')==nil)
        """)

    def test_no_supplemental_ocio_placement(self):
        main = (ROOT / "main.lua").read_text(encoding="utf-8-sig")
        self.assertNotIn("D.add_ocio_catalog", main)
        self.assertNotIn('"ocio_progress.json"', main)

    def test_both_card_descriptions_explain_shared_completion(self):
        main = (ROOT / "main.lua").read_text(encoding="utf-8-sig")
        block = main[main.index("function D.shared_card_description"):main.index("local function load_data()")]
        lua = LuaRuntime()
        lua.execute("D={};" + block + """
          for _,id in ipairs({'mk_sb1fhd3n','mk_n617e2xa'}) do
            local a,b=D.shared_card_description(id,'original','original')
            assert(a~='original' and b:find('location identifiers') and b:find('two cards'))
          end
          local a,b=D.shared_card_description('other','original','original')
          assert(a=='original' and b=='original')
        """)
