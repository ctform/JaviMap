import unittest
from pathlib import Path
from lupa import LuaRuntime

MODULE = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker/auto_progress.lua"


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(MODULE.read_text(encoding="utf-8-sig").replace("return M", "_G.adapter = M"))
        self.lua.execute("""
            calls = 0
            result = 0
            api = {
              native_id = function(name) return 123 end,
              native = function(name, key)
                calls = calls + 1
                if result == "error" then error("failure") end
                return result
              end
            }
            entry = {provider="collectable_key", key="0x12345678",
              semantics="individual_collected", confidence="verified_live"}
            map = {schema=1, build="1.0.2.1", entries={a=entry}}
            known = {a=true, b=true}
        """)

    def test_read_tristate(self):
        self.assertFalse(self.lua.eval('adapter.read(api, entry.key)'))
        self.lua.execute('result = 2')
        self.assertTrue(self.lua.eval('adapter.read(api, entry.key)'))
        for result in ['nil', '-1', '"1"', '"error"', '0.5']:
            self.lua.execute('result = ' + result)
            self.assertEqual(self.lua.eval('adapter.read(api, entry.key)'), (None, 'invalid native result'))

    def test_invalid_never_calls_native(self):
        self.lua.execute('api.native_id = function() return nil end')
        self.lua.eval('adapter.read(api, entry.key)')
        self.lua.eval('adapter.read(api, "123")')
        self.assertEqual(self.lua.eval('calls'), 0)

    def test_gate_revalidation_and_invalidation(self):
        self.lua.execute('probe = adapter.new(map, known, api)')
        self.lua.execute('probe:step(false, 8)')
        self.assertEqual(self.lua.eval('calls'), 0)
        self.lua.execute('probe:step(true, 8)')
        self.assertFalse(self.lua.eval('probe:done("a")'))
        self.lua.execute('result = 1; probe:step(true, 8)')
        self.assertTrue(self.lua.eval('probe:done("a")'))
        self.lua.execute('result = nil; changed = probe:step(true, 8)')
        self.assertEqual(self.lua.eval('#changed'), 1)
        self.assertIsNone(self.lua.eval('probe:done("a")'))
        self.lua.execute('probe:step(false, 8)')
        self.assertIsNone(self.lua.eval('probe:done("a")'))
        self.lua.execute('result = 0; probe:step(true, 8)')
        self.assertFalse(self.lua.eval('probe:done("a")'))

    def test_mapping_rejections(self):
        for change in ['map.build="other"', 'entry.key="bad"',
                       'entry.confidence="candidate_review"',
                       'map.entries.b=entry', 'known.a=nil']:
            with self.subTest(change=change):
                self.setUp()
                self.lua.execute(change)
                result = self.lua.eval('adapter.new(map, known, api)')
                self.assertIsNone(result[0])

    def test_budget(self):
        self.lua.execute('probe = adapter.new(map, known, api); probe:step(true, 1000)')
        self.assertEqual(self.lua.eval('calls'), 1)

    def test_round_robin_and_cap(self):
        self.lua.execute('''
            map.entries = {}
            known = {}
            for i = 1, 20 do
              local id = string.format("item%02d", i)
              known[id] = true
              map.entries[id] = {provider="collectable_key", key=string.format("0x%08x", i),
                semantics="individual_collected", confidence="verified_live"}
            end
            result = 1
            probe = adapter.new(map, known, api)
            probe:step(true, 1000)
        ''')
        self.assertEqual(self.lua.eval('calls'), 16)
        self.assertIsNone(self.lua.eval('probe:done("item17")'))
        self.lua.execute('probe:step(true, 4)')
        self.assertTrue(self.lua.eval('probe:done("item20")'))
        self.lua.execute('result = 0; probe:step(true, 1)')
        self.assertFalse(self.lua.eval('probe:done("item01")'))
        self.assertEqual(self.lua.eval('#probe:invalidate()'), 19)
        self.assertIsNone(self.lua.eval('probe:done("item20")'))


if __name__ == "__main__":
    unittest.main()
