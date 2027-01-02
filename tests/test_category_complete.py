import unittest
from pathlib import Path
from lupa import LuaRuntime

class CategoryCompleteTests(unittest.TestCase):
    def test_only_nonempty_fully_done_groups(self):
        src=Path('src/lua/random-event-tracker/main.lua').read_text(encoding='utf-8-sig')
        start=src.index('function D.display_group_stats(')
        end=src.index('\nend',src.index('function D.group_complete(',start))+4
        lua=LuaRuntime(unpack_returned_tuples=True)
        lua.execute("D={gtotal={[1]=3,[2]=3,[3]=0},gdone={[1]=3,[2]=2,[3]=0},gindex={}}")
        lua.execute(src[start:end])
        self.assertTrue(lua.eval('D.group_complete(1)'))
        self.assertFalse(lua.eval('D.group_complete(2)'))
        self.assertFalse(lua.eval('D.group_complete(3)'))
        self.assertFalse(lua.eval('D.group_complete(4)'))
        lua.execute('D.gdone[1]=2')
        self.assertFalse(lua.eval('D.group_complete(1)'))
