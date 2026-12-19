"""LLM tool-loop unit test using a fake HTTP response, not a live provider."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from app import agent, config

class FakeClient:
    def __init__(self,*args,**kwargs):
        self.requests=[]
    async def __aenter__(self):
        return self
    async def __aexit__(self,*args):
        pass
    async def post(self,url,headers,json):
        self.requests.append(json)
        if len(self.requests)==1:
            message={"content":None,"tool_calls":[{"id":"call-1","type":"function","function":{"name":"list_appointments","arguments":"{}"}}]}
        else:
            assert json["messages"][-1]["role"]=="tool"
            assert json["messages"][-1]["content"]=="[]"
            message={"content":"No appointments."}
        return SimpleNamespace(raise_for_status=lambda:None,json=lambda:{"choices":[{"message":message}]})

class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_llm_dynamic_tool_selection_and_synthesis(self):
        calls=[]
        async def call(name,args,raw=False):
            calls.append((name,args,raw))
            return []
        tool=SimpleNamespace(name="list_appointments",description="List appointments",inputSchema={"type":"object"})
        with patch.object(config,"LLM_API_KEY","test-key"),patch.object(config,"LLM_MODEL","mock-model"),patch.object(agent.httpx,"AsyncClient",FakeClient):
            result=await agent.llm_agent("Show appointments",[],None,[tool],call)
        self.assertEqual(result,"No appointments.")
        self.assertEqual(calls,[("list_appointments",{},True)])

    async def test_rules_requires_date(self):
        async def never(*args,**kwargs):
            self.fail("Tool should not be called before required date is known")
        result=await agent.rules_agent("Book a meeting with Rahul at 10 AM",None,never)
        self.assertIn("Specify today",result)

if __name__ == "__main__":
    unittest.main()
