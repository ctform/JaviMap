import unittest
from pathlib import Path
from lupa import LuaRuntime

MAIN = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker/main.lua"


class WreckGroupingTests(unittest.TestCase):
    def test_children_are_unique_and_list_keeps_site(self):
        source = MAIN.read_text("utf8")
        block = source[source.index("-- Treasures remain their original tasks"):source.index("local function current_list()")]
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('D={byid={},ocio_doubloons={"mk_s04eapgp","mk_ea5mdt0z","mk_fyt398pa","mk_w72fff80"},belpoint_items={"mk_bavp1545","mk_qyf8arfz","mk_mvmwmx8f","mk_fwgg89rn","mk_vsfajy20"}}' + block)
        lua.execute("""
          local seen, sites, count = {}, 0, 0
          for site, children in pairs(D.wreck_children) do
            sites=sites+1
            D.byid[site]={id=site}
            for _,id in ipairs(children) do
              assert(not seen[id]); seen[id]=true
              D.byid[id]={id=id}; count=count+1
              assert(D.wreck_parent[id]==site)
            end
            local list=D.wreck_list(site)
            if D.virtual_wreck(site) then
              assert(#list==#children)
            else
              assert(list[1].id==site and #list==#children+1)
            end
          end
          assert(sites==8 and count==45 and #D.wreck_list("__belpoint_strait")==5)
          for _,id in ipairs(D.belpoint_items) do assert(D.wreck_parent[id]=="__belpoint_strait") end
          assert(#D.wreck_list("mk_qp0jwx62")==5)
          assert(#D.wreck_list("__bobcat_dive_site")==6)
          assert(not D.wreck_children["mk_s8bgrpqq"] and not D.wreck_parent["mk_s8bgrpqq"])
          assert(D.wreck_list("unknown")==nil)
        """)
