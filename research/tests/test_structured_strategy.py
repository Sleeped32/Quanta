import copy
import json
from pathlib import Path
import unittest
from quanta_research.structured_strategy import batch_columns,compile_strategy,component_catalog

FIXTURE = Path(__file__).resolve().parents[2]/"tests/reference/spot-strategy-v1.json"


class StructuredTests(unittest.TestCase):
    def setUp(self):
        self.spec=json.loads(FIXTURE.read_text())

    def test_canonical_and_semantic_revision(self):
        plan=compile_strategy(self.spec)
        self.spec["nodes"].reverse()
        self.assertEqual(plan,compile_strategy(self.spec))
        self.spec["allocation"]["quantity_atoms"]+=1
        self.assertNotEqual(plan.revision,compile_strategy(self.spec).revision)

    def test_ports_parameters_cycles_and_discovery(self):
        catalog={c["id"]:c for c in component_catalog()}
        self.assertEqual(catalog["and"]["inputs"],{"left":"boolean","right":"boolean"})
        self.assertEqual(catalog["rsi"]["parameters"]["period"]["max"],512)
        for node,changes in [("short",{"period":True}),("short",{"period":0}),("short",{"input":"enter"}),
                             ("short",{"input":"short"}),("enter",{"left":"missing"}),("close",{"version":2})]:
            spec=copy.deepcopy(self.spec)
            next(n for n in spec["nodes"] if n["id"]==node).update(changes)
            with self.assertRaises(ValueError):
                compile_strategy(spec)

    def test_nested_logic_and_unknown(self):
        self.spec["nodes"].extend([{"id":"inverse","op":"not","version":1,"input":"up"},
                                   {"id":"either","op":"or","version":1,"left":"up","right":"inverse"}])
        self.spec["entry"]="either"
        columns=batch_columns(compile_strategy(self.spec),tuple(i*100000000 for i in range(1,12)))
        self.assertIsNone(columns["either"][0])
        self.assertTrue(columns["either"][-1])

    def test_reusable_prior_channel_breakout(self):
        from quanta_research.structured_strategy import instantiate_composite
        nodes=[dict(id="channel",op="rolling_high",version=1,input="price",period=2),
               dict(id="prior",op="lag",version=1,input="channel",period=1),
               dict(id="breakout",op="ge",version=1,left="price",right="prior")]
        spec,output=instantiate_composite(self.spec,instance="fast",nodes=nodes,
                    bindings={"price":"close"},output="breakout")
        spec2,out2=instantiate_composite(spec,instance="other",nodes=nodes,
                    bindings={"price":"close"},output="breakout")
        columns=batch_columns(compile_strategy(spec2),(1,4,3,5))
        self.assertEqual(columns[output],(None,None,False,True))
        self.assertEqual(columns[out2],columns[output])
        self.assertEqual(len(self.spec["nodes"]),9)
        with self.assertRaises(ValueError):
            instantiate_composite(spec,instance="fast",nodes=nodes,bindings={"price":"close"},output="breakout")
