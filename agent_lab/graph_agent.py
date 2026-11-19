"""Explicit agent loop with durable approval and a replay-safe local ticket effect."""
import argparse
import json
import logging
from pathlib import Path
import re
import time
from typing import Annotated, TypedDict
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.types import Command, interrupt
from agent_lab.shared import SYSTEM, make_model, make_tools, message_summary, validate_question
from agent_lab.store import put_ticket
from lab import ROOT

LOG = logging.getLogger('agent_lab')
DATA = ROOT / '.agent-data'

class State(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    model_calls: int
    tool_calls: int
    request_id: str
    model_name: str
    ticket_summary: str
    approved: bool
    status: str
    ticket_id: str

def build_graph(checkpointer, ticket_db, model_override=None):
    tools = make_tools()
    allowed = {t.name for t in tools}
    node = ToolNode(tools, handle_tool_errors='Tool input failed validation or execution. Correct the request; do not repeat it unchanged.')

    def call_model(state):
        count = state.get('model_calls', 0)
        if count >= 4:
            raise ValueError('Model-call budget exhausted; no further calls will be made.')
        model = model_override if model_override is not None else make_model(state.get('model_name') or None)
        started = time.perf_counter()
        response = model.bind_tools(tools).invoke([SystemMessage(content=SYSTEM), *state['messages']])
        LOG.info('node=model request_id=%s call=%s latency_ms=%.1f', state['request_id'], count+1,
                 (time.perf_counter()-started)*1000)
        return {'messages': [response], 'model_calls': count + 1}

    def call_tools(state):
        calls = state['messages'][-1].tool_calls
        total = state.get('tool_calls', 0) + len(calls)
        if total > 3:
            raise ValueError('Tool-call budget exhausted before tool execution.')
        if any(call['name'] not in allowed for call in calls):
            raise ValueError('Unknown tool rejected before execution.')
        LOG.info('node=tools request_id=%s count=%s', state['request_id'], len(calls))
        return {**node.invoke(state), 'tool_calls': total}

    def after_model(state):
        return 'tools' if state['messages'][-1].tool_calls else 'prepare'

    def prepare(state):
        return {'status': 'awaiting_approval' if state.get('ticket_summary') else 'completed'}

    def approval(state):
        # No side effects before interrupt: this node restarts on resume.
        decision = interrupt({'action': 'create_local_training_ticket', 'summary': state['ticket_summary'],
                              'request_id': state['request_id'], 'instruction': 'Resume with an explicit approve or reject decision.'})
        if type(decision) is not bool:
            raise ValueError('Approval must be a boolean, not a string or object.')
        return {'approved': decision, 'status': 'approved' if decision else 'rejected'}

    def write_ticket(state):
        if state.get('approved') is not True:
            raise PermissionError('Explicit approval is required before writing a ticket.')
        ticket_id = put_ticket(ticket_db, state['request_id'], state['ticket_summary'])
        LOG.info('node=write_ticket request_id=%s ticket_id=%s', state['request_id'], ticket_id)
        return {'ticket_id': ticket_id, 'status': 'completed'}

    graph = StateGraph(State)
    graph.add_node('agent', call_model)
    graph.add_node('tools', call_tools)
    graph.add_node('prepare', prepare)
    graph.add_node('approval', approval)
    graph.add_node('write_ticket', write_ticket)
    graph.add_edge(START, 'agent')
    graph.add_conditional_edges('agent', after_model, {'tools': 'tools', 'prepare': 'prepare'})
    graph.add_edge('tools', 'agent')
    graph.add_conditional_edges('prepare', lambda s: 'approval' if s.get('ticket_summary') else END,
                                {'approval': 'approval', END: END})
    graph.add_conditional_edges('approval', lambda s: 'write_ticket' if s['approved'] else END,
                                {'write_ticket': 'write_ticket', END: END})
    graph.add_edge('write_ticket', END)
    return graph.compile(checkpointer=checkpointer)

def describe(graph, config):
    snapshot = graph.get_state(config)
    pending = [i.value for task in snapshot.tasks for i in task.interrupts]
    return {'thread_id': config['configurable']['thread_id'],
            'mode': 'ollama' if snapshot.values.get('model_name') else 'scripted demo (no LLM)',
            'status': 'failed' if any(task.error for task in snapshot.tasks) else snapshot.values.get('status', 'not_started'), 'next': list(snapshot.next),
            'model_calls': snapshot.values.get('model_calls', 0),
            'tool_calls': snapshot.values.get('tool_calls', 0),
            'ticket_id': snapshot.values.get('ticket_id'), 'pending_approval': pending,
            'messages': message_summary(snapshot.values.get('messages', []))}

def execute(action, thread_id, question=None, ticket=None, decision=None, model_name=None, data_dir=DATA):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', thread_id):
        raise ValueError('Thread ID must be 1–64 letters, digits, underscores or hyphens.')
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    config = {'configurable': {'thread_id': thread_id}, 'recursion_limit': 24}
    with SqliteSaver.from_conn_string(str(data_dir / 'checkpoints.sqlite')) as saver:
        graph = build_graph(saver, data_dir / 'tickets.sqlite')
        snapshot = graph.get_state(config)
        if action == 'start':
            if snapshot.values:
                raise ValueError('Thread already exists. Inspect status or choose a new thread ID.')
            validate_question(question or '')
            if ticket is not None and (not ticket.strip() or len(ticket) > 300):
                raise ValueError('Ticket summary must contain 1–300 characters.')
            graph.invoke({'messages': [HumanMessage(content=question)], 'request_id': thread_id,
                          'model_calls': 0, 'tool_calls': 0, 'model_name': model_name or '',
                          'ticket_summary': ticket or '', 'status': 'running'}, config)
        elif action == 'resume':
            if not snapshot.values:
                raise ValueError('Unknown thread ID.')
            if type(decision) is not bool:
                raise ValueError('An explicit boolean approval decision is required.')
            if any(task.interrupts for task in snapshot.tasks):
                graph.invoke(Command(resume=decision), config)
            elif snapshot.next:
                raise ValueError('Thread is not awaiting approval. Use retry for a failed node.')
            # A completed run is returned unchanged; repeated resume cannot duplicate writes.
        elif action == 'retry':
            if not snapshot.values or not snapshot.next:
                raise ValueError('There is no pending work to retry.')
            if any(task.interrupts for task in snapshot.tasks):
                raise ValueError('Approval is pending; use resume with a decision.')
            graph.invoke(None, config)
        elif action != 'status':
            raise ValueError('Unknown action.')
        return describe(graph, config)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['start', 'status', 'resume', 'retry'])
    parser.add_argument('--thread', required=True, help='Persistent run ID; use a new ID for a new request')
    parser.add_argument('--question')
    parser.add_argument('--ticket', help='Optional local-only ticket summary to approve after answering')
    parser.add_argument('--decision', choices=['approve', 'reject'])
    parser.add_argument('--model', help='Local Ollama tool-capable model; start only, persisted for resume')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    try:
        result = execute(args.action, args.thread, args.question, args.ticket,
                         None if args.decision is None else args.decision == 'approve', args.model)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except Exception as exc:
        parser.exit(1, f'{type(exc).__name__}: {exc}\n')

if __name__ == '__main__':
    main()
