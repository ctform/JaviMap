import unittest
from pathlib import Path

from lupa import LuaRuntime


MODULE = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker/auto_progress.lua"


class ProgressBatcherTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute("adapter = (function()\n" + MODULE.read_text(encoding="utf-8-sig") + "\nend)()")
        self.lua.execute('''
            reads = {}
            values = {a=true, b=false, c=true}
            function read_entry(entry)
              reads[#reads + 1] = entry.id
              local value = values[entry.id]
              if value == "error" then error("unavailable") end
              return value
            end
            readers = {
              {category="styles", entries={{id="a"}, {id="b"}}, read=read_entry},
              {category="second", entries={{id="c"}}, read=read_entry}
            }
        ''')

    def test_small_reader_does_not_repeat_in_one_batch(self):
        self.lua.execute('batch=assert(adapter.new_batcher(readers)); batch:step(true, 1); reads={}; batch:step(true, 3)')
        self.assertEqual(len(set(self.lua.eval('reads').values())), 3)

    def test_styles_can_coexist_with_verified_category(self):
        self.lua.execute("""
            cfg={schema=2,build="1.0.2.1",allow_style_candidates=true,
              style_candidates={s="0x00000001"},categories={
              ["unique-weapon"]={provider="collectable_key",entries={
              w={key="0x00000002",confidence="verified_live",semantics="individual_collected"}}}}}
            known={s="style-magazine",w="unique-weapon"}
            api={native_id=function() return 1 end,native=function() return 1 end}
            batch=assert(adapter.new(cfg,known,api)); batch:step(true,8)
            assert(batch:done("w") and batch:done("s"))
            cfg.style_candidates.s="0x00000002"
            assert(adapter.new(cfg,known,api)==nil)
            cfg.allow_style_candidates=false
            batch=assert(adapter.new(cfg,known,api)); batch:step(true,8)
            assert(batch:done("s")==nil)
        """)

    def test_gun_trial_rejects_shared_ownership(self):
        self.lua.execute("""
          e={base="0x00000001",qualifier="0x00000002",owner="0x00000003",
             confidence="candidate",semantics="variant_owned",also={"b"}}
          cfg={schema=2,build="1.0.2.1",categories={
            ["unique-weapon"]={provider="stat_int",entries={a=e}}}}
          known={a="unique-weapon",b="unique-weapon"}
          api={native_id=function() return 1 end,buffer=function()
             return {set_u32=function()end,i32=function() return 1 end} end,
             native=function() return true end}
          assert(adapter.new(cfg,known,api)==nil)
          cfg.allow_weapon_candidates=true
          assert(adapter.new(cfg,known,api)==nil)
          e.also=nil
          cfg.categories["unique-weapon"].entries.b=e
          assert(adapter.new(cfg,known,api)==nil)
          cfg.categories["unique-weapon"].entries.b=nil
          batch=assert(adapter.new(cfg,known,api))
          assert(#batch:step(true,1)==1 and batch:done("a") and batch:done("b")==nil)
          e.also={"b"}
          known.b="style-magazine"
          assert(adapter.new(cfg,known,api)==nil)
        """)

    def test_multiple_categories_share_a_bounded_fair_budget(self):
        self.lua.execute('batch = assert(adapter.new_batcher(readers)); batch:step(true, 2, "save-a")')
        self.assertEqual(self.lua.eval('#reads'), 2)
        self.lua.execute('batch:step(true, 2, "save-a")')
        self.assertTrue(self.lua.eval('batch:done("a")'))
        self.assertFalse(self.lua.eval('batch:done("b")'))
        self.assertTrue(self.lua.eval('batch:done("c")'))
        self.assertEqual(self.lua.eval('#reads'), 4)

    def test_invalid_results_do_not_confirm_or_block_other_categories(self):
        self.lua.execute('values.a="error"; values.b="true"; batch=assert(adapter.new_batcher(readers)); batch:step(true, 8, "save-a")')
        self.assertIsNone(self.lua.eval('batch:done("a")'))
        self.assertIsNone(self.lua.eval('batch:done("b")'))
        self.assertTrue(self.lua.eval('batch:done("c")'))
        self.lua.execute('values.a=true; values.b=false; batch:step(true, 8, "save-a")')
        self.assertTrue(self.lua.eval('batch:done("a")'))
        self.assertFalse(self.lua.eval('batch:done("b")'))

    def test_invalid_read_removes_previous_confirmation(self):
        self.lua.execute('batch=assert(adapter.new_batcher(readers)); batch:step(true, 8, "save-a"); values.a=nil')
        self.assertTrue(self.lua.eval('batch:done("a")'))
        self.lua.execute('changed=batch:step(true, 8, "save-a"); found=false; for _, id in ipairs(changed) do if id=="a" then found=true end end')
        self.assertTrue(self.lua.eval('found'))
        self.assertIsNone(self.lua.eval('batch:done("a")'))
        self.assertTrue(self.lua.eval('batch:done("c")'))

    def test_save_switch_and_loading_clear_only_derived_state(self):
        self.lua.execute('''
            manual = {a=true}
            batch=assert(adapter.new_batcher(readers))
            batch:step(true, 8, "save-a")
            values.a=nil; values.c=false
            batch:step(true, 0, "save-b")
        ''')
        self.assertIsNone(self.lua.eval('batch:done("a")'))
        self.assertIsNone(self.lua.eval('batch:done("c")'))
        self.assertTrue(self.lua.eval('manual.a'))
        self.lua.execute('batch:step(true, 8, "save-b")')
        self.assertIsNone(self.lua.eval('batch:done("a")'))
        self.assertFalse(self.lua.eval('batch:done("c")'))
        self.lua.execute('batch:step(false, 8, "save-b")')
        self.assertIsNone(self.lua.eval('batch:done("c")'))
        self.assertTrue(self.lua.eval('manual.a'))

    def test_duplicate_ids_are_rejected(self):
        self.lua.execute('readers[2].entries[1].id="a"')
        result = self.lua.eval('adapter.new_batcher(readers)')
        self.assertIsNone(result[0])

    def test_save_switch_reports_each_changed_id_once(self):
        self.lua.execute('''
            batch=assert(adapter.new_batcher(readers))
            batch:step(true, 8, "save-a")
            changed=batch:step(true, 8, "save-b")
            counts={}
            for _, id in ipairs(changed) do counts[id]=(counts[id] or 0)+1 end
        ''')
        for marker in ("a", "b", "c"):
            self.assertEqual(self.lua.eval(f'counts["{marker}"]'), 1)

    def test_loading_never_calls_readers(self):
        self.lua.execute('batch=assert(adapter.new_batcher(readers)); batch:step(false, 8, "save-a")')
        self.assertEqual(self.lua.eval('#reads'), 0)

    def test_private_categories_use_independent_native_readers(self):
        self.lua.execute('''
            -- Synthetic keys and buffers, never game data.
            calls = {}
            function buffer(size)
              assert(size == 64)
              local data = {}
              return {
                set_u32=function(self, offset, value) data[offset]=value end,
                u32=function(self, offset) return data[offset] or 0 end,
                i32=function(self, offset) return data[offset] or 0 end,
                u8=function(self, offset) return data[offset] or 0 end,
                data=data
              }
            end
            api = {
              buffer=buffer,
              native_id=function(name) return 1 end,
              native=function(name, first, output)
                calls[#calls + 1] = name
                if name == "COLLECTABLE::_COLLECTABLE_GET_NUM_FOUND" then
                  assert(first == 1)
                  return 1
                end
                assert(first:u32(0) == 2 and first:u32(4) == 3 and first:u32(8) == 4)
                output.data[0] = 1
                return true
              end
            }
            map = {schema=2, build="1.0.2.1", categories={
              ["style-magazine"]={provider="collectable_key", entries={
                a={key="0x00000001", semantics="individual_collected", confidence="verified_live"}}},
              ["unique-weapon"]={provider="stat_bool", entries={
                b={base="0x00000002", qualifier="0x00000003", owner="0x00000004",
                   semantics="individual_collected", confidence="verified_live"}}}
            }}
            known = {a="style-magazine", b="unique-weapon"}
            batch = assert(adapter.new(map, known, api))
            batch:step(true, 8, "save-a")
        ''')
        self.assertTrue(self.lua.eval('batch:done("a")'))
        self.assertTrue(self.lua.eval('batch:done("b")'))
        self.assertEqual(self.lua.eval('#calls'), 2)
        self.assertTrue(self.lua.eval('calls[1] ~= calls[2]'))
        self.lua.execute('api.native=function() return false end; batch:step(true, 8, "save-a")')
        self.assertIsNone(self.lua.eval('batch:done("a")'))
        self.assertIsNone(self.lua.eval('batch:done("b")'))

    def test_private_category_mismatch_rejected(self):
        self.lua.execute('''
            map={schema=2, build="1.0.2.1", categories={
              ["style-magazine"]={provider="collectable_key", entries={
                a={key="0x00000001", semantics="individual_collected", confidence="verified_live"}}}
            }}
            known={a="unique-weapon"}
        ''')
        result = self.lua.eval('adapter.new(map, known, {})')
        self.assertIsNone(result[0])

    def test_stat_int_requires_success_and_valid_output(self):
        self.lua.execute('''
            result = 0
            success = true
            function buffer(size)
              local data = {}
              return {
                set_u32=function(self, offset, value) data[offset]=value end,
                i32=function(self, offset) return data[offset] or 0 end,
                u8=function(self, offset) return data[offset] or 0 end,
                data=data
              }
            end
            api={buffer=buffer, native_id=function() return 1 end,
              native=function(name, id, output)
                assert(name == "STATS::STAT_ID_GET_INT")
                output.data[0]=result
                return success
              end}
            map={schema=2, build="1.0.2.1", categories={
              ["unique-weapon"]={provider="stat_int", entries={
                a={base="0x00000001", qualifier="0x00000002", owner="0x00000003",
                  semantics="individual_collected", confidence="verified_live"}}}}}
            batch=assert(adapter.new(map, {a="unique-weapon"}, api))
            batch:step(true, 1, "save-a")
        ''')
        self.assertFalse(self.lua.eval('batch:done("a")'))
        self.lua.execute('result=2; batch:step(true, 1, "save-a")')
        self.assertTrue(self.lua.eval('batch:done("a")'))
        self.lua.execute('success=false; batch:step(true, 1, "save-a")')
        self.assertIsNone(self.lua.eval('batch:done("a")'))


if __name__ == "__main__":
    unittest.main()
