"""Exercise the rendered checklist data path with a simulated ViceLua frame clock."""
import json
import unittest
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker"


def catalog_entries(cfg):
    return 723 + sum(len(v) for v in cfg["collectibles"].values()) - 2


def start(mapping, private=None):
    lua = LuaRuntime(unpack_returned_tuples=True)
    g = lua.globals()
    g.defaults = lua.table_from(mapping, recursive=True)
    g.private = lua.table_from(private, recursive=True) if private is not None else None
    g.source = (ROOT / "auto_progress.lua").read_text("utf-8-sig")
    main = (ROOT / "main.lua").read_text("utf-8-sig")
    code = main[main.index("-- Game-derived completion"):main.index("local function load_progress()")]
    lua.execute("""
      D={tasks={},byid={},groups={},gindex={},bygroup={},bucket_groups={collectible={}}}
      S={done={}}; now=1000; running=true; reads=0; delay=0; logs={}; positive=true
      function add(slug,entries)
        local gi=#D.groups+1
        D.groups[gi]={slug=slug,bucket="collectible"}; D.gindex[slug]=gi
        table.insert(D.bucket_groups.collectible,slug)
        for id in pairs(entries) do
          local t={id=id,gi=gi,en="variant",img="image"}
          table.insert(D.tasks,t); D.byid[id]=t
        end
      end
      add("unique-weapon",defaults.variants)
      add("style-magazine",defaults.styles)
      for slug,entries in pairs(defaults.cards) do add(slug,entries) end
      if D.byid.mk_sb1fhd3n and not D.byid.mk_n617e2xa then
        local t={id="mk_n617e2xa",gi=D.byid.mk_sb1fhd3n.gi}
        D.byid[t.id]=t; table.insert(D.tasks,t)
      end
      for slug,entries in pairs(defaults.collectibles or {}) do add(slug,entries) end
      for id,primary in pairs(defaults.links) do
        local t={id=id,gi=1,en="variant",img="image"}
        D.byid[id]=t; table.insert(D.tasks,t)
      end
      while #D.tasks<4999 do
        local t={id="manual-"..#D.tasks,gi=2}
        D.byid[t.id]=t; table.insert(D.tasks,t)
      end
      S.done[D.tasks[1].id]=true
      os.time=function()return math.floor(now/1000)end
      vh={
        ticks=function()return math.floor(now)end,
        flow_state=function()return {running=running}end,
        read_file=function(path)
          if path=="auto_progress.lua" then return source end
          if path=="auto_progress.json" then return private and "private" end
          if path=="auto_progress.defaults.json" then return "defaults" end
        end,
        json={decode=function(raw) return _G[raw] end},
        log=function(msg)table.insert(logs,msg)end,
        buffer=function()return {set_u32=function()end,i32=function()return positive and 1 or 0 end,
                                  u8=function()return 0 end}end,
        native_id=function()return 1 end,
        native=function(name)
          if name:find("PLAYING") then return true end
          if name:find("LOADING") then return loading==true end
          if name:find("SWITCH") or name:find("PENDING") then return false end
          if name:find("CATEGORY_GET_") then return nil end
          now=now+delay
          if name:find("GET_BOOL") then return true end
          if name:find("DISCOVERED") then return positive end
          reads=reads+1
          if name:find("GET_INT") then return true end
          return positive and 1 or 0
        end
      }
    """ + code + """
      compute_counts()
      function frame() D.poll_auto_progress("A") end
      function check_counts()
        local done=D.total_done
        compute_counts()
        assert(done==D.total_done)
      end
    """)
    return lua


class BundledRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / "auto_progress.defaults.json").read_text("utf8"))
        self.entries = catalog_entries(self.cfg)

    def test_frame_budget_full_pass_and_reload(self):
        lua = start(self.cfg)
        target = self.entries + 2
        lua.execute("""
          running=false; frame(); assert(reads==0)
          running=true; delay=0.04
          for i=1,600 do
            now=1000+i*1000/24
            local prev=reads; frame()
            assert(reads-prev<=12)
            if D.total_done==TARGET then break end
          end
          assert(D.total_done==TARGET and D.weapon_summary.found==72 and now<22000)
          assert(table.concat(logs," "):find("entries=ENTRIES"))
          check_counts()
          loading=true; frame(); assert(D.total_done==0)
          loading=false; positive=false
          for i=1,120 do now=now+33; frame() end
          assert(D.total_done==0 and D.weapon_summary.found==0)
          check_counts()
        """.replace("TARGET", str(target)).replace("ENTRIES", str(self.entries)))

    def test_background_polls_each_frame_with_budget(self):
        lua = start(self.cfg)
        lua.execute("""
          running=true
          for i=1,2000 do now=1000+i*1000/24; frame() end
          now=now+33; frame()
          local before=reads
          now=now+33; frame()
          assert(reads>before and reads-before<=258)
        """)

    def test_unknown_story_and_opt_out_do_not_sample(self):
        lua = start(self.cfg)
        lua.execute("vh.flow_state=nil; frame(); assert(reads==0)")
        lua = start(self.cfg, {"story_mode_confirmed": False})
        lua.execute("frame(); assert(reads==0 and not D.model_reader)")

    def test_yields_after_expensive_native(self):
        lua = start(self.cfg)
        lua.execute("delay=2; frame(); assert(reads==1); now=now+33; frame(); assert(reads==2)")
