import unittest
from pathlib import Path

from lupa import LuaRuntime

from tools.import_weapon_discovery import parse_weapons

SCRIPTS = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker"


class SignalTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().adapter = self.lua.execute((SCRIPTS / "auto_progress.lua").read_text("utf-8-sig"))
        self.lua.execute("""
          keys, hits, calls = {}, {}, 0
          for i=1,72 do
            keys[string.format("model-%02d", i)] = string.format("0x%08x", i)
            hits[i] = i <= 33
          end
          api = {native_id=function() return 1 end,
            native=function(name, player, kind, key)
              calls=calls+1
              assert(name=="PLAYER::_GET_HAS_PLAYER_DISCOVERED_CHARACTER_NAME_SP")
              assert(player==0 and kind==5)
              return hits[key]
            end}
        """)

    def test_partial_sweeps_save_change_and_loading(self):
        self.lua.execute("""
          local probe=assert(adapter.new_weapon_discovery(keys, api))
          local function check(found, known)
            local s=probe:summary()
            assert(s.found==found and s.known==known and s.total==72)
          end
          check(0,0)
          probe:step(true,15,"A")
          check(15,15)
          for i=1,3 do probe:step(true,16,"A") end
          probe:step(true,9,"A")
          check(33,72)
          assert(calls==72 and probe:done("model-72")==false)
          probe:step(true,0,"B")
          check(0,0)
          assert(probe:done("model-01")==nil)
          for i=1,72 do hits[i]=i>57 end
          for i=1,5 do probe:step(true,16,"B") end
          check(15,72)
          probe:step(false,16,"B")
          check(0,0)
        """)

    def test_unknown_never_counts_or_sticks(self):
        self.lua.execute("""
          local probe=assert(adapter.new_weapon_discovery(keys, api))
          for i=1,5 do probe:step(true,16,"A") end
          hits[9],hits[10]=nil,1
          probe:step(true,2,"A")
          assert(probe:summary().found==31 and probe:summary().known==70)
          api.native_id=function() return 0 end
          probe:step(true,1,"A")
          assert(calls==82 and probe:done("model-11")==nil)
          assert(adapter.read_discovery(api, 2, keys["model-01"])==nil)
        """)

    def test_invalid_mappings(self):
        self.lua.execute("""
          for _,bad in ipairs({false,1,"bad","0x00000002"}) do
            keys["model-01"]=bad
            assert(not adapter.new_weapon_discovery(keys, api))
          end
          keys["model-01"]=nil
          assert(not adapter.new_weapon_discovery(keys, api))
          assert(calls==0)
        """)

    def test_local_import_is_scoped_and_lossless(self):
        rows = ['{ "g-%d", "Label", keys = { 0x%x } },' % (i, i) for i in range(1, 73)]
        source = '\n'.join(['{ id = "weapon", kind = 5, spots = {', *rows, '} },', rows[0]])
        self.assertEqual(parse_weapons(source)["g-1"], "0x00000001")
        for invalid in (source.replace(rows[1], rows[0]), source.replace("0x2 ", "0x1 "),
                        source.replace("kind = 5", "kind = 3"), source.replace(rows[1], "")):
            with self.assertRaises(ValueError):
                parse_weapons(invalid)

    def test_shared_budget_and_invalidation(self):
        self.lua.execute("""
          local pins, known = {}, {}
          for i=1,16 do
            local id="pin-"..i
            known[id]="other"
            pins[id]={key=keys[string.format("model-%02d", i)],
                      semantics="individual_collected",confidence="verified_live"}
          end
          local read=api.native
          local pin_calls=0
          api.native=function(name,...)
            if name:find("COLLECTABLE") then pin_calls=pin_calls+1; return 1 end
            return read(name,...)
          end
          local cfg={schema=2,build="1.0.2.1",weapon_discovery=keys,
                     categories={other={provider="collectable_key",entries=pins}}}
          local batch=assert(adapter.new(cfg,known,api))
          assert(#batch:step(true,16,"A")==12 and pin_calls==12 and calls==4)
          for i=1,4 do batch:step(true,1,"A") end
          assert(calls==5 and pin_calls==15 and batch:done("model-01")==nil)
          batch:step(true,0,"B")
          assert(batch.weapon_discovery:summary().known==0)
          batch:step(true,16,"B")
          batch:invalidate()
          assert(batch.weapon_discovery:summary().known==0)
        """)

    def test_story_poll_is_independent_of_pins_and_manual_ticks(self):
        main = (SCRIPTS / "main.lua").read_text("utf-8-sig")
        block = main[main.index("-- Game-derived completion"):main.index("local function load_progress()")]
        block += main[main.index("local function current_list()"):main.index("local function focused_task()")]
        block += main[main.index("local function toggle_done(t)"):main.index("  if S.active == t.id then", main.index("local function set_destination(t)"))] + "end\n"
        self.lua.globals().module_source = (SCRIPTS / "auto_progress.lua").read_text("utf-8-sig")
        self.lua.execute("""
          D={tasks={{id="pin",gi=1}},groups={{slug="unique-weapon",bucket="collectible"}},byid={pin={gi=1}}}
          D.gindex={["unique-weapon"]=1}; D.bygroup={[1]=D.tasks}
          D.bucket_groups={collectible={"unique-weapon"}}
          ui={view="list",group_slug="base-weapons",list_filter=3}
          S={done={manual=true,["model-63"]=true}}
          names={}
          for id in pairs(keys) do names[id]="Base "..id end
          cfg={schema=2,build="1.0.2.1",build_confirmed="1.0.2.1",story_mode_confirmed=true,
            allow_category_crosswalks=true,categories={},weapon_discovery=keys,weapon_names=names}
          now=0; os.time=function() return now end
          vh={native_id=api.native_id,read_file=function() return module_source end,
            log=function() end,json={decode=function() return cfg end},
            native=function(name,...)
              if name:find("DISCOVERED") then return api.native(name,...) end
              return name:find("PLAYING")~=nil
            end}
        """ + block + """
          compute_counts()
          for i=1,18 do now=i; D.poll_auto_progress("A") end
          assert(D.weapon_summary.found==33 and D.weapon_summary.known==72)
          assert(next(D.game_done)==nil and D.total_done==33 and S.done.manual)
          assert(D.groups[2].name_en=="Weapons" and D.gdone[2]==33 and D.gtotal[2]==72)
          assert(D.bdone.collectible==33 and D.btotal.collectible==73 and D.total==73)
          assert(D.bucket_groups.collectible[2]=="base-weapons")
          local done=current_list()
          assert(#done==33 and done[33].en=="Base model-33")
          assert(D.byid[done[1].id]==nil and #D.tasks==1)
          toggle_done(done[1]); set_destination(done[1])
          assert(S.active==nil and S.done[done[1].id]==nil)
          ui.list_filter=2
          assert(#current_list()==39)
          D.poll_auto_progress("B")
          assert(#current_list()==0)
          ui.list_filter=3
          assert(#current_list()==0)
          hits[1]=false; hits[72]=true; hits[33]=nil
          for i=19,24 do now=i; D.poll_auto_progress("B") end
          local after=current_list()
          assert(#after==32 and after[1].en=="Base model-02" and after[32].en=="Base model-72")
          D.poll_auto_progress("C")
          assert(D.weapon_summary==nil and S.done.manual and D.total_done==0)
        """)
