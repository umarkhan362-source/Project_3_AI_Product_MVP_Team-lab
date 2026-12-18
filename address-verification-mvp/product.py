import asyncio
import concurrent.futures as cf
import json
import os
import sys
import threading

from mcp import Client, StdioServerParameters

import agent

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.environ.get('DOCS_DIR', os.path.join(HERE, 'docs'))


def write_config(filter_injections=True):
    with open(os.path.join(HERE, 'server_config.json'), 'w', encoding='utf-8') as f:
        json.dump({'doc_dirs': [DOCS], 'chunk_size': 800, 'overlap': 150,
                   'staff_only': ['rider_guidelines.md'],
                   'filter_injections': filter_injections}, f, indent=2)


def server_params():
    return StdioServerParameters(command=sys.executable,
                                 args=[os.path.join(HERE, 'address_server.py')])


class _Runtime:
    def __init__(self):
        write_config()
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.error = None
        self.tools = self.names = None
        threading.Thread(target=self._thread, daemon=True).start()
        if not self.ready.wait(timeout=600):
            raise RuntimeError('The assistant took too long to start.')
        if self.error:
            raise RuntimeError(f'The assistant could not start: {self.error}')

    def _thread(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._main())

    async def _main(self):
        self.q = asyncio.Queue()
        try:
            async with Client(server_params()) as client:
                self.tools, self.names = await agent.make_tools(client)
                await client.call_tool('search_documents',
                                       {'query': 'phone number rules', 'top_k': 1})
                self.ready.set()
                while True:
                    fn, fut = await self.q.get()
                    try:
                        fut.set_result(await fn(client))
                    except Exception as e:
                        fut.set_exception(e)
        except Exception as e:
            self.error = f'{type(e).__name__}: {e}'
            self.ready.set()

    def call(self, fn, timeout=180):
        fut = cf.Future()
        self.loop.call_soon_threadsafe(self.q.put_nowait, (fn, fut))
        return fut.result(timeout)


_RT = None
_LOCK = threading.Lock()


def _runtime():
    global _RT
    with _LOCK:
        if _RT is None:
            _RT = _Runtime()
    return _RT


def _summary(tool, args):
    if tool == 'send_address_request':
        return (f"Send a {args.get('channel', 'whatsapp')} message to the customer of order "
                f"{args.get('order_id', '?')} asking for the missing address parts")
    return f'{tool}({json.dumps(args)})'


def _prior(history, question):
    items = list(history or [])
    if items and items[-1].get('role') == 'user' and items[-1].get('content') == question:
        items = items[:-1]
    items = [m for m in items if m.get('role') in ('user', 'assistant') and m.get('content')]
    return [{'role': m['role'], 'content': str(m['content'])[:600]} for m in items[-6:]]


def answer(question: str, history: list) -> dict:
    rt = _runtime()
    pending = []

    def confirm(name, args):
        pending.append({'tool': name, 'args': args, 'summary': _summary(name, args)})
        return False

    prior = _prior(history, question)
    out = rt.call(lambda client: agent.run_agent(
        question, confirm, client, rt.tools, rt.names, history=prior))
    action = pending[0] if pending else None
    text = out['answer'] or ''
    if action:
        text = f"I can do that: {action['summary']}. Please confirm below."
    return {'answer': text, 'sources': out['sources'], 'pending_action': action,
            'usage': {'in': out['tokens_in'], 'out': out['tokens_out'], 'steps': out['steps']}}


def execute_action(action: dict) -> str:
    if action['tool'] not in agent.SIDE_EFFECTS:
        return 'Sorry, that action is not allowed.'
    rt = _runtime()
    r = rt.call(lambda client: client.call_tool(action['tool'], action['args']))
    text = r.content[0].text if r.content else ''
    if r.is_error:
        return 'Sorry, that action failed. Nothing was sent.'
    try:
        data = json.loads(text)
    except Exception:
        data = {}
    if 'error' in data:
        return f"Not done: {data['error']}"
    sent = data.get('message', '')
    return f"Done: {action['summary']}.\n\nMessage sent ({data.get('language', '')}): {sent}"
