"""Bounded first-pass polling with synthetic, uneven category sizes."""
import unittest
from pathlib import Path

from lupa import LuaRuntime

MODULE = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker/auto_progress.lua"


class StartupScanTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().adapter = self.lua.execute(MODULE.read_text(encoding="utf-8-sig"))
        self.lua.execute("""
          reads, seen, enabled = 0, {}, true
          function record(id)
            seen[id] = (seen[id] or 0) + 1
            reads = reads + 1
            return enabled
          end
          local groups = {}
          local function add(category, size)
            local entries = {}
            for i=1,size do entries[i] = {id=category.."-"..i} end
            groups[#groups+1] = {category=category,entries=entries,read=function(entry)
              return record(entry.id)
            end}
          end
          for i,size in ipairs({24,12,18,36,36,36,24,24,24,24,24,24,36,36,30,24,24,24}) do
            add("cards"..i,size)
          end
          add("variants",123)
          add("styles",45)
          local keys = {}
          for i=1,72 do keys["model-"..i] = string.format("0x%08x",i) end
          models = assert(adapter.new_weapon_discovery(keys, {
            native_id=function() return 1 end,
            native=function(_,_,_,key) return record("model-"..key) end
          }))
          batch = assert(adapter.new_batcher(groups,models))
        """)

    def test_all_720_sampled_once_before_normal_polling(self):
        self.lua.execute("""
          local frames,reported = 0,{}
          while batch:needs_sweep() do
            local changed,count = batch:step_burst(true,8,"A")
            assert(count==8)
            for _,id in ipairs(changed) do
              assert(not reported[id] and not id:find("^model") and batch:done(id))
              reported[id]=true
            end
            frames=frames+1
            if frames==45 then
              local variants=0
              for id in pairs(seen) do
                if id:find("^variants") then variants=variants+1 end
              end
              -- No backlog of stat reads concentrated in the last frames.
              assert(variants>=45 and variants<=65)
            end
            assert(frames<=90)
          end
          assert(frames==90 and reads==720 and models:summary().found==72)
          local pins=0
          for id,n in pairs(seen) do
            assert(n==1)
            if reported[id] then pins=pins+1 end
          end
          assert(pins==648)
          local changed,n=batch:step_burst(true,8,"A")
          assert(n==0 and #changed==0)
          batch:step(true,16,"A")
          assert(reads==736 and not batch:needs_sweep())
        """)

    def test_save_switch_and_loading_restart_both_caches(self):
        self.lua.execute("""
          batch:step_burst(true,16,"A")
          assert(models:summary().found>0)
          local changed,n=batch:step_burst(true,0,"B")
          assert(n==0 and #changed>0 and batch:needs_sweep() and models:summary().known==0)
          for _,id in ipairs(changed) do assert(batch:done(id)==nil) end
          enabled=false
          for i=1,45 do batch:step_burst(true,16,"B") end
          assert(not batch:needs_sweep() and models:summary().known==72)
          assert(models:summary().found==0 and batch:done("variants-123")==false)
          changed,n=batch:step_burst(false,8,"B")
          assert(n==0 and #changed==648 and reads==736 and models:summary().known==0)
          assert(batch:needs_sweep())
        """)

    def test_background_refresh_preserves_previous_values_and_save(self):
        self.lua.execute("""
          for i=1,45 do batch:step_burst(true,16,"A") end
          assert(not batch:needs_sweep())
          batch:restart_sweep()
          assert(batch:needs_sweep() and models:needs_sweep())
          assert(models:summary().found==72 and batch:done("variants-123"))
          enabled=false
          local changed=0
          for i=1,45 do
            local ids,n=batch:step_burst(true,16,"A")
            changed=changed+#ids
            assert(n==16)
          end
          assert(not batch:needs_sweep() and changed==648 and reads==1440)
          for _,count in pairs(seen) do assert(count==2) end
          assert(models:summary().known==72 and models:summary().found==0)
          batch:restart_sweep()
          local old,n=batch:step_burst(true,0,"B")
          assert(n==0 and #old==648 and models:summary().known==0)
        """)

    def test_restart_preserves_pin_and_model_cursors(self):
        self.lua.execute("""
          batch:step_burst(true,4,"A")
          assert(seen["cards1-1"]==1 and seen["model-1"]==1)
          batch:restart_sweep()
          batch:step_burst(true,4,"A")
          assert(seen["cards1-2"]==1 and seen["model-10"]==1)
          assert(seen["cards1-1"]==1 and seen["model-1"]==1)
        """)

    def test_time_and_entry_limits_survive_resumption(self):
        self.lua.execute("""
          local _,n=batch:step_burst(true,200,"A",function()return reads>=5 end)
          assert(n==5 and reads==5)
          _,n=batch:step_burst(true,200,"A")
          assert(n==16 and reads==21)
          _,n=batch:step_burst(true,0,"A")
          assert(n==0 and reads==21)
          while batch:needs_sweep() and reads<721 do
            _,n=batch:step_burst(true,16,"A",function()return true end)
            assert(n==1)
          end
          assert(reads==720)
          for _,count in pairs(seen) do assert(count==1) end
        """)

    def test_empty_and_failed_reads_finish_without_false_positives(self):
        self.lua.execute("""
          assert(not adapter.new_batcher({}):needs_sweep())
          local b=assert(adapter.new_batcher({{category="a",entries={{id="x"},{id="y"}},
            read=function(e) if e.id=="x" then error("unknown") end;return false end}}))
          local ids,n=b:step_burst(true,16)
          assert(n==2 and not b:needs_sweep() and #ids==1 and ids[1]=="y")
          assert(b:done("x")==nil and b:done("y")==false)
          b:invalidate()
          assert(b:needs_sweep())
        """)
