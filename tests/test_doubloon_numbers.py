import unittest,json
from pathlib import Path
from lupa import LuaRuntime

class DoubloonNumbersTest(unittest.TestCase):
    def test_group_label_uses_stable_catalog_position(self):
        src=Path('src/lua/random-event-tracker/main.lua').read_text(encoding='utf-8-sig')
        start=src.index('    local group = D.groups[t.gi]\n    if group and group.slug == "gold-doubloon"')
        end=src.index('    local avail_sub',start)
        fragment=src[start:end]
        lua=LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
          D={groups={{slug='gold-doubloon'},{slug='mural'}}}
          function TF(_,n) return ' · #'..n..' in group' end
          sub='Area'
          function units(s) return #s end
          function truncate(s,n) return s:sub(1,n) end
          x,w,right_edge,sub=0,800,800,'Area'
          t={gi=1,group_pos=87}
        """)
        self.assertEqual(lua.execute(fragment+'\nreturn sub'), 'Area · #87 in group')
        lua.execute("t={gi=2,group_pos=1}")
        lua.execute("sub='Area'")
        self.assertEqual(lua.execute(fragment+'\nreturn sub'),'Area')
        cfg=json.loads(Path('src/lua/random-event-tracker/auto_progress.defaults.json').read_text(encoding='utf-8-sig'))
        self.assertEqual(len(cfg['collectibles']['gold-doubloon']),103)
