import unittest
from pathlib import Path

from lupa import LuaRuntime


SCRIPTS = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker"


class MultiIntegrationTests(unittest.TestCase):
    def test_reviewed_weapon_locations_share_only_game_ownership(self):
        source = (SCRIPTS / "main.lua").read_text(encoding="utf-8-sig")
        block = source[source.index("-- Game-derived completion"):source.index("local function load_progress()")]
        LuaRuntime().execute("D={}; S={done={}}" + chr(10) + block + """
          D.byid={a={en="One",img="one"},b={en="One",img="one"},c={en="Two",img="two"}}
          local known={a="unique-weapon",b="unique-weapon",c="unique-weapon"}
          local cfg={categories={["unique-weapon"]={provider="stat_int",entries={
            a={semantics="variant_owned"}}}},reviewed_weapon_locations={b="a"}}
          D.weapon_source=assert(D.weapon_locations(cfg,known))
          S.done.a=true
          assert(not D.effective_done("b"))
          D.game_done.a=true
          assert(D.effective_done("b") and not D.effective_done("c"))
          D.game_done.a=nil
          assert(not D.effective_done("b") and S.done.a)
          cfg.reviewed_weapon_locations.c="a"
          assert(not D.weapon_locations(cfg,known))
        """)

    def test_opt_in_crosswalk_resets_on_save_change_before_poll_interval(self):
        source = (SCRIPTS / "main.lua").read_text(encoding="utf-8-sig")
        block = source[source.index("-- Game-derived completion"):source.index("local function load_progress()")]
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().module_source = (SCRIPTS / "auto_progress.lua").read_text(encoding="utf-8-sig")
        lua.execute('''
          S = {done={manual=true}}
          D = {tasks={{id="style",gi=1},{id="second",gi=2},{id="manual",gi=1}},
            groups={{bucket="collectible",slug="style-magazine"},{bucket="collectible",slug="unique-weapon"}},
            byid={style={gi=1},second={gi=2},manual={gi=1}}}
          now, loading, style_count, stat_count, stat_ok, pending = 100, false, 1, 1, true, false
          os.time=function() return now end
          function buffer(size)
            local data={}
            return {set_u32=function(self,k,v) data[k]=v end,
              i32=function(self,k) return data[k] or 0 end,
              u8=function(self,k) return data[k] or 0 end, data=data}
          end
          cfg={story_mode_confirmed=true, build_confirmed="1.0.2.1", allow_category_crosswalks=true,
            schema=2, build="1.0.2.1", categories={
              ["style-magazine"]={provider="collectable_key",entries={
                style={key="0x00000001",semantics="individual_collected",confidence="verified_live"}}},
              ["unique-weapon"]={provider="stat_bool",entries={
                second={base="0x00000002",qualifier="0x00000003",owner="0x00000004",
                  semantics="individual_collected",confidence="verified_live"}}}}}
          vh={buffer=buffer, read_file=function(name)
              if name=="auto_progress.lua" then return module_source end
              if name=="auto_progress.json" then return "config" end
              return nil end,
            json={decode=function() return cfg end}, native_id=function() return 1 end,
            log=function() end,
            native=function(name, first, output)
              if name=="SCRIPT::_SAVEGAME_IS_LOAD_PENDING" then return pending end
              if name=="DLC::GET_IS_LOADING_SCREEN_ACTIVE" then return loading end
              if name=="STREAMING::IS_PLAYER_SWITCH_IN_PROGRESS" then return false end
              if name=="PLAYER::IS_PLAYER_PLAYING" then return true end
              if name=="COLLECTABLE::_COLLECTABLE_GET_NUM_FOUND" then return style_count end
              if name=="STATS::STAT_ID_GET_BOOL" then output.data[0]=stat_count; return stat_ok end
              error("unexpected native: " .. name)
            end}
        ''')
        lua.execute(block + '''
          compute_counts(); D.poll_auto_progress("save-a")
          assert(D.effective_done("style") and D.effective_done("second"))
          assert(D.total_done == 3 and S.done.manual and S.done.style == nil and S.done.second == nil)
          pending=true; D.poll_auto_progress("save-a")
          assert(D.total_done == 1 and S.done.manual)
          pending=false
          now=102; D.poll_auto_progress("save-a")
          assert(D.total_done == 3)
          pending=nil; D.poll_auto_progress("save-a")
          assert(D.total_done == 1 and S.done.manual)
          pending=false
          now=103; style_count=0; stat_ok=false
          D.poll_auto_progress("save-b")
          assert(not D.effective_done("style") and not D.effective_done("second"))
          assert(D.total_done == 1 and D.effective_done("manual"))
          now=104; D.poll_auto_progress("save-b")
          assert(D.total_done == 1)
          now=106; style_count=1; stat_ok=true; D.poll_auto_progress("save-b")
          assert(D.total_done == 3)
          now=108; loading=true; D.poll_auto_progress("save-b")
          assert(D.total_done == 1 and S.done.manual)
        ''')
        lua.execute("""
          now=109; loading=false
          vh.native_id=function(name) if not name:find("LOAD_PENDING") then return 1 end end
          pending=true
        """)
        lua.execute(block + """
          compute_counts(); D.poll_auto_progress()
          assert(D.total_done==3)
          loading=true; now=110; D.poll_auto_progress()
          assert(D.total_done==1)
        """)
        lua.execute('''
          now, loading, native_calls = 110, false, 0
          cfg.allow_category_crosswalks=false
          vh.native=function() native_calls=native_calls+1; return true end
        ''')
        lua.execute(block + '''
          compute_counts(); D.poll_auto_progress("save-a")
          assert(native_calls == 0 and D.total_done == 1 and S.done.manual)
          assert(not D.effective_done("style") and not D.effective_done("second"))
        ''')

    def test_stat_diagnostics_gated_by_config(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().adapter = lua.execute((SCRIPTS / "auto_progress.lua").read_text(encoding="utf-8-sig"))
        lua.execute("""
          logs = {}
          stat_mode = "ok_true"
          function buffer(size)
            local data = {}
            return {
              set_u32 = function(self, k, v) data[k] = v end,
              u8 = function(self, k) return data[k] or 0 end,
              i32 = function(self, k) return data[k] or 0 end,
              data = data,
            }
          end
          api = {
            buffer = buffer,
            native_id = function(name)
              if name == "PLAYER::_GET_HAS_PLAYER_DISCOVERED_CHARACTER_NAME_SP" then return 0 end
              return 1
            end,
            log = function(msg) logs[#logs + 1] = msg end,
            native = function(name, input, output)
              if stat_mode == "ok_true" then output.data[0] = 1; return true end
              if stat_mode == "ok_false" then output.data[0] = 0; return true end
              if stat_mode == "native_false" then return false end
              if stat_mode == "throw" then error("boom") end
              return nil
            end,
          }
          known = { gun_a = "unique-weapon" }
          cfg = {
            schema = 2,
            build = "1.0.2.1",
            diagnostics = false,
            categories = {
              ["unique-weapon"] = {
                provider = "stat_bool",
                entries = {
                  gun_a = {
                    base = "0x00000001",
                    qualifier = "0x00000002",
                    owner = "0x00000003",
                    semantics = "individual_collected",
                    confidence = "verified_live",
                  }
                }
              }
            }
          }
          probe = assert(adapter.new(cfg, known, api))
          probe:step(true, 1)
          assert(#logs == 0, "expected no logs when diagnostics is false")

          cfg.diagnostics = true
          probe = assert(adapter.new(cfg, known, api))
          stat_mode = "ok_true"; probe:step(true, 1)
          stat_mode = "ok_false"; probe:step(true, 1)
          stat_mode = "native_false"; probe:step(true, 1)
          stat_mode = "throw"; probe:step(true, 1)
        """)
        logs = list(lua.eval("logs").values())
        self.assertEqual(len(logs), 4)
        self.assertIn("stat_bool category=unique-weapon marker=gun_a status=ok native_ok=true raw=1 value=true", logs[0])
        self.assertIn("stat_bool category=unique-weapon marker=gun_a status=ok native_ok=true raw=0 value=false", logs[1])
        self.assertIn("stat_bool category=unique-weapon marker=gun_a status=ok native_ok=false raw=nil value=nil", logs[2])
        self.assertIn("stat_bool category=unique-weapon marker=gun_a status=error", logs[3])
        self.assertIn("value=nil", logs[3])

    def test_stat_int_falls_back_to_stat_bool_and_logs_both(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().adapter = lua.execute((SCRIPTS / "auto_progress.lua").read_text(encoding="utf-8-sig"))
        lua.execute("""
          logs = {}
          calls = {}
          int_ok, int_val = true, 0
          bool_ok, bool_val = true, 1
          function buffer(size)
            local data = {}
            return {
              set_u32 = function(self, k, v) data[k] = v end,
              u8 = function(self, k) return data[k] or 0 end,
              i32 = function(self, k) return data[k] or 0 end,
              data = data,
            }
          end
          api = {
            buffer = buffer,
            native_id = function(name)
              if name == "PLAYER::_GET_HAS_PLAYER_DISCOVERED_CHARACTER_NAME_SP" then return 0 end
              return 1
            end,
            log = function(msg) logs[#logs + 1] = msg end,
            native = function(name, input, output)
              calls[#calls + 1] = name .. ":" .. tostring(input.data[0]) .. ":" .. tostring(input.data[4]) .. ":" .. tostring(input.data[8])
              if name == "STATS::STAT_ID_GET_INT" then
                output.data[0] = int_val
                return int_ok
              end
              if name == "STATS::STAT_ID_GET_BOOL" then
                output.data[0] = bool_val
                return bool_ok
              end
              error("unexpected native: " .. name)
            end,
          }
          known = { trial_marker = "unique-weapon" }
          cfg = {
            schema = 2,
            build = "1.0.2.1",
            diagnostics = true,
            categories = {
              ["unique-weapon"] = {
                provider = "stat_int",
                entries = {
                  trial_marker = {
                    base = "0x00000011",
                    qualifier = "0x00000012",
                    owner = "0x00000013",
                    semantics = "individual_collected",
                    confidence = "verified_live",
                  }
                }
              }
            }
          }
          probe = assert(adapter.new(cfg, known, api))

          -- Case 1: stat_int == 0 -> stat_bool == 1 (true)
          int_ok, int_val, bool_ok, bool_val = true, 0, true, 1
          probe:step(true, 1)
          assert(probe:done("trial_marker") == true, "expected fallback true when stat_int=0 and stat_bool=1")

          -- Case 2: stat_int native_ok=false -> stat_bool == 1 (true)
          int_ok, int_val, bool_ok, bool_val = false, 0, true, 1
          probe:step(true, 1)
          assert(probe:done("trial_marker") == true, "expected fallback true when stat_int native_ok=false")

          -- Case 3: stat_int == 0 -> stat_bool native_ok=false (keeps valid stat_int false)
          int_ok, int_val, bool_ok, bool_val = true, 0, false, 0
          probe:step(true, 1)
          assert(probe:done("trial_marker") == false, "expected valid stat_int=0 to stay false when fallback unavailable")

          -- Case 4: stat_int == 1 (no fallback call)
          calls = {}
          int_ok, int_val, bool_ok, bool_val = true, 1, false, 0
          probe:step(true, 1)
          assert(probe:done("trial_marker") == true)
          assert(#calls == 1 and calls[1]:find("STAT_ID_GET_INT"), "expected no fallback call when stat_int > 0")
        """)
        logs = list(lua.eval("logs").values())
        self.assertGreaterEqual(len(logs), 7)
        self.assertIn("stat_int category=unique-weapon marker=trial_marker status=ok native_ok=true raw=0 value=false", logs[0])
        self.assertIn("stat_bool category=unique-weapon marker=trial_marker status=ok native_ok=true raw=1 value=true fallback=true", logs[1])
        self.assertIn("stat_int category=unique-weapon marker=trial_marker status=ok native_ok=false raw=nil value=nil", logs[2])
        self.assertIn("stat_bool category=unique-weapon marker=trial_marker status=ok native_ok=true raw=1 value=true fallback=true", logs[3])

    def test_variant_discovery_requires_explicit_matching_key(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().adapter = lua.execute((SCRIPTS / "auto_progress.lua").read_text(encoding="utf-8-sig"))
        lua.execute("""
          logs = {}
          discovery_calls = 0
          function buffer(size)
            local data = {}
            return {
              set_u32 = function(self, k, v) data[k] = v end,
              u8 = function(self, k) return data[k] or 0 end,
              i32 = function(self, k) return data[k] or 0 end,
              data = data,
            }
          end
          api = {
            buffer = buffer,
            native_id = function() return 1 end,
            log = function(msg) logs[#logs + 1] = msg end,
            native = function(name, a, b, c)
              if name == "STATS::STAT_ID_GET_INT" then b.data[0] = 0; return true end
              if name == "STATS::STAT_ID_GET_BOOL" then b.data[0] = 0; return true end
              if name == "PLAYER::_GET_HAS_PLAYER_DISCOVERED_CHARACTER_NAME_SP" then
                discovery_calls = discovery_calls + 1
                return true
              end
              error("unexpected native: " .. name)
            end,
          }
          known = { trial_marker = "unique-weapon" }
          cfg = {
            schema = 2,
            build = "1.0.2.1",
            diagnostics = true,
            categories = {
              ["unique-weapon"] = {
                provider = "stat_int",
                entries = {
                  trial_marker = {
                    base = "0x00000011",
                    qualifier = "0x00000012",
                    owner = "0x00000013",
                    semantics = "individual_collected",
                    confidence = "verified_live",
                  }
                }
              }
            }
          }
          probe = assert(adapter.new(cfg, known, api))
          probe:step(true, 1)
          assert(probe:done("trial_marker") == false)
          assert(discovery_calls == 0)
        """)
        self.assertEqual(len(lua.eval("logs")), 2)
        lua.execute("""
          cfg.variant_discovery={trial_marker="0x00000013"}
          probe=assert(adapter.new(cfg, known, api))
          probe:step(true,1)
          assert(discovery_calls==0 and not probe:done("trial_marker"))
          cfg.variant_discovery={trial_marker="0x00000012"}
          probe=assert(adapter.new(cfg, known, api))
          probe:step(true,1)
          assert(discovery_calls==1 and probe:done("trial_marker"))
        """)


if __name__ == "__main__":
    unittest.main()
