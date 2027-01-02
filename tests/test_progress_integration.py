import unittest
from pathlib import Path

from lupa import LuaRuntime

MAIN = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker/main.lua"


class IntegrationTests(unittest.TestCase):
    def test_initial_sync_restores_unmarked_progress_in_batches(self):
        source = MAIN.read_text(encoding="utf-8-sig")
        block = source[source.index("-- Game-derived completion"):source.index("local function load_progress()")]
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
          S = {done={manual=true}}
          D = {tasks={}, groups={{bucket="collectible", slug="style-magazine"}}, byid={}}
          local candidates = {}
          for i=1,20 do
            local id = "item" .. i
            local task = {id=id, gi=1}
            D.tasks[i], D.byid[id] = task, task
            candidates[id] = string.format("0x%08x", i)
          end
          now, reads, loading = 100, 0, true
          os.time = function() return now end
          vh = {
            read_file=function() return "config" end,
            json={decode=function() return {story_mode_confirmed=true, build_confirmed="1.0.2.1",
              allow_style_candidates=true, style_candidates=candidates} end},
            native_id=function() return 1 end, log=function() end,
            native=function(name)
              if name == "DLC::GET_IS_LOADING_SCREEN_ACTIVE" then return loading end
              if name == "STREAMING::IS_PLAYER_SWITCH_IN_PROGRESS" then return false end
              if name == "PLAYER::IS_PLAYER_PLAYING" then return true end
              reads=reads+1
              return 1
            end
          }
        """)
        lua.execute(block + """
          compute_counts()
          D.poll_auto_progress()
          assert(reads == 0 and D.total_done == 0)
          loading=false; now=102; D.poll_auto_progress()
          assert(reads == 20 and D.total_done == 20)
          now=104; D.poll_auto_progress()
          assert(reads == 40 and D.total_done == 20)
          now=106; D.poll_auto_progress()
          assert(reads == 60 and D.total_done == 20)
          for _, task in ipairs(D.tasks) do
            assert(D.effective_done(task.id) and S.done[task.id] == nil)
          end
          loading=true; now=108; D.poll_auto_progress()
          assert(D.total_done == 0)
          loading=false; now=110; D.poll_auto_progress()
          assert(D.total_done == 20)
        """)

    def test_game_completion_is_separate_and_revalidated(self):
        source = MAIN.read_text(encoding="utf-8-sig")
        block = source[source.index("-- Game-derived completion"):source.index("local function load_progress()")]
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
          S = {done={manual=true}}
          D = {tasks={{id="mk_pzpetqse", gi=1}, {id="manual", gi=1}},
               groups={{bucket="collectible", slug="style-magazine"}},
               byid={mk_pzpetqse={gi=1}, manual={gi=1}}}
          count, loading, switching, now = 0, false, false, 100
          os.time = function() return now end
          logs = {}
          vh = {
            read_file=function() return "config" end,
            json={decode=function() return {story_mode_confirmed=true, build_confirmed="1.0.2.1", diagnostics=true,
              allow_style_candidates=true, style_candidates={mk_pzpetqse="0x79ac573f"}} end},
            native_id=function() return 1 end,
            log=function(s) logs[#logs+1]=s end,
            native=function(name)
              if name == "DLC::GET_IS_LOADING_SCREEN_ACTIVE" then return loading end
              if name == "STREAMING::IS_PLAYER_SWITCH_IN_PROGRESS" then return switching end
              if name == "PLAYER::IS_PLAYER_PLAYING" then return true end
              return count
            end
          }
        """)
        lua.execute(block + """
          compute_counts(); D.poll_auto_progress()
          assert(not D.effective_done("mk_pzpetqse") and D.total_done == 1)
          now=102; count=1; D.poll_auto_progress()
          assert(D.effective_done("mk_pzpetqse") and D.total_done == 2)
          assert(table.concat(logs, " "):find("count=1"))
          assert(S.done.mk_pzpetqse == nil and S.done.manual)
          now=104; loading=true; D.poll_auto_progress()
          assert(not D.effective_done("mk_pzpetqse") and D.total_done == 1)
          now=106; loading=false; count=0; D.poll_auto_progress()
          assert(not D.effective_done("mk_pzpetqse") and D.effective_done("manual"))
          now=108; count=1; D.poll_auto_progress()
          assert(D.effective_done("mk_pzpetqse"))
          now=110; switching=true; D.poll_auto_progress()
          assert(not D.effective_done("mk_pzpetqse") and D.effective_done("manual"))
          now=112; switching=false; count=0; D.poll_auto_progress()
          assert(not D.effective_done("mk_pzpetqse"))
          now=114; count=1; D.poll_auto_progress()
          assert(D.effective_done("mk_pzpetqse"))
          now=116; count="unknown"; D.poll_auto_progress()
          assert(not D.effective_done("mk_pzpetqse") and D.effective_done("manual"))
          now=118; count=1; D.poll_auto_progress()
          assert(D.effective_done("mk_pzpetqse") and D.total_done == 2)
        """)

    def test_main_compiles(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        result = lua.eval("function(s) local f, err = load(s); return f ~= nil, err end")(
            MAIN.read_text(encoding="utf-8-sig"))
        self.assertTrue(result[0], result[1])
