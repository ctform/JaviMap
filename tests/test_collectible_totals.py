import unittest
from pathlib import Path
from lupa import LuaRuntime

MODULE = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker/auto_progress.lua"


class CategoryTotalsTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().adapter = self.lua.execute(MODULE.read_text(encoding="utf-8-sig"))
        self.lua.execute("""
          calls, found, total = 0, 7, 99
          api = {native_id=function() return 1 end, native=function(name, hash, sub)
            calls=calls+1
            assert(sub == 0)
            if name == 'COLLECTABLE::_COLLECTABLE_CATEGORY_GET_COUNT' then return total end
            if name == 'COLLECTABLE::_COLLECTABLE_CATEGORY_GET_NUM_FOUND' then return found end
            error('unexpected native')
          end}
          totals=adapter.new_category_totals(api)
        """)

    def test_ready_gate_and_game_count(self):
        self.lua.execute("totals:poll(false, 'save1', 0)")
        self.assertEqual(self.lua.eval("calls"), 0)
        self.lua.execute("for t=0,30000,2000 do totals:poll(true, 'save1', t) end")
        self.assertEqual(self.lua.eval("totals:get('gold-doubloon').found"), 7)
        self.assertEqual(self.lua.eval("totals:get('gold-doubloon').total"), 99)
        self.assertIsNone(self.lua.eval("totals:get('kenton-treasure')"))

    def test_invalid_and_save_switch_clear_observations(self):
        self.lua.execute("for t=0,30000,2000 do totals:poll(true, 'save1', t) end")
        self.lua.execute("found=100; totals:poll(true, 'save2', 32000)")
        self.assertIsNone(self.lua.eval("totals:get('gold-doubloon')"))
        self.lua.execute("totals:poll(false, 'save2', 34000)")
        self.assertIsNone(self.lua.eval("totals:get('gold-doubloon')"))

    def test_bad_native_results_are_unknown(self):
        self.lua.execute("found=-1; for t=0,30000,2000 do totals:poll(true, 'save', t) end")
        self.assertIsNone(self.lua.eval("totals:get('gold-doubloon')"))
        self.lua.execute("found=nil; for t=32000,60000,2000 do totals:poll(true, 'save', t) end")
        self.assertIsNone(self.lua.eval("totals:get('gold-doubloon')"))

    def test_poll_budget_and_unavailable_native(self):
        self.lua.execute("api.native_id=function() return nil end; totals:poll(true, 'save', 0)")
        self.assertEqual(self.lua.eval("calls"), 0)
        self.lua.execute("api.native_id=function() return 1 end; totals:poll(true, 'save', 100)")
        self.assertEqual(self.lua.eval("calls"), 2)
        self.lua.execute("totals:poll(true, 'save', 2000)")
        self.assertEqual(self.lua.eval("calls"), 4)

    def test_snapshot_is_immutable_and_partial_sum_is_unknown(self):
        self.lua.execute("for t=0,6000,2000 do totals:poll(true, 'save', t) end")
        self.lua.execute("local v=totals:get('gold-doubloon'); v.found=88")
        self.assertEqual(self.lua.eval("totals:get('gold-doubloon').found"), 7)
        self.lua.execute("""
          api.native=function(name,hash)
            if hash == 0x364e85a0 then error('unavailable') end
            return name:find('NUM_FOUND') and 1 or 10
          end
          for t=8000,14000,2000 do totals:poll(true,'save',t) end
        """)
        self.assertIsNone(self.lua.eval("totals:get('meteorite')"))

    def test_meteorite_increment_reports_only_stable_single_delta(self):
        self.lua.execute("""
          for t=0,6000,2000 do assert(totals:poll(true,'save',t)==nil) end
          found=8
          api.native=function(name,hash)
            if name:find('NUM_FOUND') then return hash==0x6f99fad6 and found or 7 end
            return total
          end
          for t=8000,14000,2000 do event=totals:poll(true,'save',t) or event end
          assert(event.slug=='meteorite' and event.found==15 and event.total==198)
          assert(totals:poll(false,'save',16000)==nil)
          event=nil
          for t=18000,24000,2000 do event=totals:poll(true,'earlier',t) or event end
          assert(event==nil)
        """)


    def test_doubloon_mismatch_and_fast_poll(self):
        self.lua.execute("""
          for t=0,1500,500 do totals:poll(true,'save',t) end
          local snapshot=totals:get('gold-doubloon')
          assert(not adapter.count_mismatch(snapshot,7))
          assert(adapter.count_mismatch(snapshot,6))
          assert(adapter.count_mismatch(snapshot,8))
          assert(not adapter.count_mismatch(nil,6))
          found=8
          for t=2000,3500,500 do totals:poll(true,'save',t) end
          snapshot=totals:get('gold-doubloon')
          assert(adapter.count_mismatch(snapshot,7))
          assert(not adapter.count_mismatch(snapshot,8))
          totals:invalidate()
          assert(not adapter.count_mismatch(totals:get('gold-doubloon'),7))
        """)
