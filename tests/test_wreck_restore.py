import unittest
from pathlib import Path
from lupa import LuaRuntime

MAIN = Path(__file__).resolve().parents[1] / 'src/lua/random-event-tracker/main.lua'


class WreckRestoreTests(unittest.TestCase):
    def test_distance_sorts_only_current_wreck(self):
        source = MAIN.read_text('utf8')
        block = source[source.index('local function current_list()'):source.index('-- Restore destination list context')]
        lua = LuaRuntime()
        lua.execute('''
          ui={view="list", group_slug="underwater-discovery", wreck_site="noche",
              kenton_view=true, list_filter=1, list_sort="dist"}
          D={gindex={["underwater-discovery"]=1}, bygroup={{}}}
          function D.row_state(t) return false end
          function D.wreck_list(site)
            if site=="noche" then return {{id="site"},{id="far",d=9},{id="near",d=1}} end
          end
          NEAR={me={ok=true,at=1}}
          function NEAR.where() end
          function NEAR.sort_by_dist(a)
            table.sort(a,function(x,y) return (x.d or 0)<(y.d or 0) end)
          end
        ''' + block + '''
          local a=current_list()
          assert(#a==3 and a[2].id=="near" and a[3].id=="far")
        ''')

    def test_destination_reopens_in_its_wreck(self):
        source = MAIN.read_text('utf8')
        helper = source[source.index('-- Restore destination list context'):source.index('local function focused_task()')]
        lua = LuaRuntime()
        lua.execute('''
          ui={wreck_site="other",kenton_view=true,list_sort="dist",chip_focus=2}
          D={wreck_parent={candle="noche"},wreck_children={noche={"candle"}},kenton_unassigned_set={},
            gindex={ ["underwater-discovery"]=1, ["kenton-treasure"]=2, other=3 },
            groups={{slug="underwater-discovery",bucket="collectibles"},
                    {slug="kenton-treasure",bucket="collectibles"},{slug="other",bucket="other"}},
            bucket_groups={collectibles={"underwater-discovery","kenton-treasure"},other={"other"}}}
          function current_list()
            if ui.wreck_site=="noche" then return {{id="noche"},{id="candle"}} end
            return {{id="unrelated"}}
          end
        ''' + helper)
        lua.execute('''
          D.restore_destination_list({id="candle",gi=2})
          assert(ui.group_slug=="underwater-discovery" and ui.wreck_site=="noche")
          assert(ui.kenton_view and ui.list_focus==2 and ui.list_sort==nil and ui.chip_focus==0)
          ui.list_sort="dist"
          D.restore_destination_list({id="noche",gi=1})
          assert(ui.wreck_site=="noche" and ui.list_focus==1 and ui.list_sort=="dist")
          D.restore_destination_list({id="unrelated",gi=3})
          assert(ui.group_slug=="other" and ui.wreck_site==nil and ui.kenton_view==nil and ui.list_sort==nil)
        ''')
