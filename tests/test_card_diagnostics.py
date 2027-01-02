import unittest
from pathlib import Path
from lupa import LuaRuntime


class CardDiagnosticsTests(unittest.TestCase):
    def test_target_transitions_unknown_and_set_summary(self):
        lua=LuaRuntime(unpack_returned_tuples=True)
        lua.globals().adapter=lua.execute((Path(__file__).resolve().parents[1]/"src/lua/random-event-tracker/auto_progress.lua").read_text("utf8"))
        lua.execute("""
          logs={}
          local api={log=function(s)table.insert(logs,s)end}
          local observe,summary,reset=adapter.card_diagnostics(api,"target")
          observe("card-test",{id="target",key="0x12345678"},false,nil,0)
          observe("card-test",{id="target",key="0x12345678"},false,nil,0)
          assert(#logs==1)
          observe("card-test",{id="target",key="0x12345678"},true,nil,1)
          observe("card-test",{id="other",key="0x12345679"},nil,"invalid native result")
          summary()
          assert(#logs==3 and logs[2]:find("status=found") and logs[3]:find("found=1 missing=0 unknown=1"))
          reset()
          observe("card-test",{id="target",key="0x12345678"},true,nil,1)
          assert(#logs==4)
        """)
