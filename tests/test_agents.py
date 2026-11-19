"""Failure and lifecycle checks. Skipped when optional agent dependencies are absent."""
import importlib.util
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

AVAILABLE = all(importlib.util.find_spec(name) is not None for name in ['langchain', 'langgraph'])

@unittest.skipUnless(AVAILABLE, 'Install requirements-agents.txt for agent tests')
class AgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def count_tickets(self):
        if not (self.folder / 'tickets.sqlite').exists():
            return 0
        with closing(sqlite3.connect(self.folder / 'tickets.sqlite')) as db:
            return db.execute('SELECT COUNT(*) FROM tickets').fetchone()[0]

    def test_langchain_real_tool_loop(self):
        from agent_lab.chain_agent import run
        result = run('calculate: (5000 + 800) * 3')
        self.assertEqual([m['type'] for m in result['messages']], ['human', 'ai', 'tool', 'ai'])
        self.assertIn('17400', result['messages'][-1]['content'])

    def test_approval_survives_reopen_and_repeated_resume(self):
        from agent_lab.graph_agent import execute
        pending = execute('start', 'approved', 'annual leave days', 'Review leave', data_dir=self.folder)
        self.assertEqual(pending['status'], 'awaiting_approval')
        self.assertEqual(self.count_tickets(), 0)
        status = execute('status', 'approved', data_dir=self.folder)
        self.assertEqual(status['pending_approval'][0]['summary'], 'Review leave')
        done = execute('resume', 'approved', decision=True, data_dir=self.folder)
        self.assertEqual(done['status'], 'completed')
        again = execute('resume', 'approved', decision=True, data_dir=self.folder)
        self.assertEqual(done['ticket_id'], again['ticket_id'])
        self.assertEqual(self.count_tickets(), 1)

    def test_rejection_and_thread_isolation(self):
        from agent_lab.graph_agent import execute
        execute('start', 'reject', 'annual leave days', 'Review', data_dir=self.folder)
        result = execute('resume', 'reject', decision=False, data_dir=self.folder)
        self.assertEqual(result['status'], 'rejected')
        self.assertEqual(self.count_tickets(), 0)
        self.assertEqual(execute('status', 'other', data_dir=self.folder)['status'], 'not_started')

    def test_reject_malformed_decision_duplicate_start_and_blank_question(self):
        from agent_lab.graph_agent import execute
        execute('start', 'existing', 'annual leave days', 'Review', data_dir=self.folder)
        with self.assertRaises(ValueError):
            execute('resume', 'existing', decision='false', data_dir=self.folder)
        with self.assertRaises(ValueError):
            execute('start', 'existing', 'anything', data_dir=self.folder)
        with self.assertRaises(ValueError):
            execute('start', 'blank', ' ', data_dir=self.folder)
        self.assertEqual(self.count_tickets(), 0)

    def test_idempotency_payload_conflict(self):
        from agent_lab.store import put_ticket
        db = self.folder / 'tickets.sqlite'
        first = put_ticket(db, 'same', 'Original')
        self.assertEqual(first, put_ticket(db, 'same', 'Original'))
        with self.assertRaises(ValueError):
            put_ticket(db, 'same', 'Changed')
        self.assertEqual(self.count_tickets(), 1)

    def test_crash_after_commit_then_retry(self):
        from agent_lab.graph_agent import execute
        from agent_lab.store import put_ticket
        execute('start', 'crash', 'annual leave days', 'Review', data_dir=self.folder)
        def commit_then_crash(*args):
            put_ticket(*args)
            raise RuntimeError('Simulated crash after effect commit, before checkpoint')
        with patch('agent_lab.graph_agent.put_ticket', side_effect=commit_then_crash):
            with self.assertRaises(RuntimeError):
                execute('resume', 'crash', decision=True, data_dir=self.folder)
        self.assertEqual(self.count_tickets(), 1)
        self.assertEqual(execute('status', 'crash', data_dir=self.folder)['status'], 'failed')
        result = execute('retry', 'crash', data_dir=self.folder)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(self.count_tickets(), 1)

    def test_graph_tool_budget_and_unknown_tool(self):
        from agent_lab.shared import ScriptedDemoModel
        from agent_lab.graph_agent import build_graph
        from langchain_core.messages import AIMessage
        from langchain_core.outputs import ChatGeneration, ChatResult
        from langgraph.checkpoint.memory import InMemorySaver
        class LoopModel(ScriptedDemoModel):
            tool_name: str = 'arithmetic'
            def _generate(self, messages, **kwargs):
                response = AIMessage(content='', tool_calls=[{'name': self.tool_name,
                     'args': {'expression': '1+1'}, 'id': f'call-{len(messages)}', 'type': 'tool_call'}])
                return ChatResult(generations=[ChatGeneration(message=response)])
        for name, pattern in [('arithmetic', 'budget'), ('delete_everything', 'Unknown tool')]:
            graph = build_graph(InMemorySaver(), self.folder/'tickets.sqlite', LoopModel(tool_name=name))
            with self.assertRaisesRegex(ValueError, pattern):
                graph.invoke({'messages': [('user', 'loop')], 'request_id': name},
                             {'configurable': {'thread_id': name}, 'recursion_limit': 24})
        graph = build_graph(InMemorySaver(), self.folder/'tickets.sqlite', LoopModel())
        with self.assertRaisesRegex(ValueError, 'Model-call budget'):
            graph.invoke({'messages': [('user', 'loop')], 'request_id': 'model-budget', 'model_calls': 4},
                         {'configurable': {'thread_id': 'model-budget'}})

    def test_langchain_tool_budget(self):
        from agent_lab.shared import ScriptedDemoModel
        from agent_lab.chain_agent import build_agent
        from langchain_core.messages import AIMessage
        from langchain_core.outputs import ChatGeneration, ChatResult
        class LoopModel(ScriptedDemoModel):
            def _generate(self, messages, **kwargs):
                return ChatResult(generations=[ChatGeneration(message=AIMessage(content='', tool_calls=[
                    {'name': 'arithmetic', 'args': {'expression': '1+1'}, 'id': str(len(messages)), 'type': 'tool_call'}]))])
        with self.assertRaisesRegex(Exception, '(?i)limit'):
            build_agent(LoopModel()).invoke({'messages': [('user', 'loop')]}, {'recursion_limit': 30})
        with self.assertRaisesRegex(Exception, '(?i)limit'):
            build_agent(LoopModel(), model_limit=2, tool_limit=10).invoke(
                {'messages': [('user', 'loop')]}, {'recursion_limit': 30})

    def test_invalid_tool_arguments_and_no_ticket(self):
        from agent_lab.shared import make_tools
        from agent_lab.graph_agent import execute
        from pydantic import ValidationError
        tools = {t.name: t for t in make_tools()}
        with self.assertRaises(ValidationError):
            tools['arithmetic'].invoke({'expression': '1+1', 'extra': 'not allowed'})
        with self.assertRaises(ValueError):
            tools['arithmetic'].invoke({'expression': '__import__("os")'})
        result = execute('start', 'no-ticket', 'calculate: 10/2', data_dir=self.folder)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['tool_calls'], 1)
        self.assertEqual(self.count_tickets(), 0)
