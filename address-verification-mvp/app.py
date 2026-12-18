import csv
import os
import re
import time
import traceback
from datetime import datetime

import streamlit as st

from product import answer, execute_action

LOG = 'feedback_log.csv'
MAX_CHARS = 1000
DIGIT_MAP = str.maketrans('\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9'
                          '\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669',
                          '01234567890123456789')
MASKS = [(r'\b\d{5}-\d{7}-\d\b', '[CNIC]'),
         (r'(?:\+92[- ]?|\b0)3\d{2}[- ]?\d{3}[- ]?\d{4}\b', '[PHONE]'),
         (r'\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b', '[EMAIL]')]

st.set_page_config(page_title='Address Check and Order Support', layout='centered')
st.title('Address Check and Order Support')
st.caption('Answers come from the store delivery documents. Messages to customers need your OK. '
           'English, Urdu and Roman Urdu are fine.')

if 'messages' not in st.session_state:
    st.session_state.messages = []
    st.session_state.pending = None
    st.session_state.session = ''


def mask(text):
    text = (text or '').translate(DIGIT_MAP)
    for pat, tag in MASKS:
        text = re.sub(pat, tag, text)
    return text


def log_event(kind, question='', reply='', extra=''):
    new = not os.path.exists(LOG)
    with open(LOG, 'a', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['time', 'kind', 'question', 'reply', 'extra', 'session'])
        w.writerow([datetime.now().isoformat(timespec='seconds'), kind,
                    mask(question), mask(reply[:300]), extra,
                    st.session_state.get('session', '')])


with st.sidebar:
    st.session_state.session = st.text_input('Session id', value=st.session_state.session,
                                             max_chars=10)
    if st.button('Start a new session'):
        st.session_state.messages = []
        st.session_state.pending = None
        log_event('session_start')
        st.rerun()

for i, m in enumerate(st.session_state.messages):
    with st.chat_message(m['role']):
        st.write(m['content'])
        if m.get('sources'):
            st.caption('Sources: ' + '; '.join(m['sources']))
        if m['role'] == 'assistant' and m.get('question') and not m.get('rated'):
            c1, c2, _ = st.columns([1, 1, 8])
            if c1.button('\U0001F44D', key=f'up{i}'):
                m['rated'] = 'up'
                log_event('rating', m.get('question', ''), m['content'], 'up')
            if c2.button('\U0001F44E', key=f'down{i}'):
                m['rated'] = 'down'
                log_event('rating', m.get('question', ''), m['content'], 'down')

if st.session_state.pending:
    act = st.session_state.pending
    st.warning(f"Confirm this action: {act['summary']}")
    c1, c2 = st.columns(2)
    if c1.button('Confirm', type='primary'):
        result = execute_action(act)
        st.session_state.messages.append({'role': 'assistant', 'content': result})
        log_event('action', '', result, act['tool'])
        st.session_state.pending = None
        st.rerun()
    if c2.button('Cancel'):
        st.session_state.messages.append(
            {'role': 'assistant', 'content': 'Cancelled. Nothing was done.'})
        log_event('action_cancelled', '', '', act['tool'])
        st.session_state.pending = None
        st.rerun()

question = st.chat_input('Paste an address, ask about delivery rules, or give an order id...')
if question and question.strip():
    question = question.strip()[:MAX_CHARS]
    st.session_state.messages.append({'role': 'user', 'content': question})
    t0 = time.perf_counter()
    try:
        with st.spinner('Checking the documents and rules...'):
            out = answer(question, st.session_state.messages)
    except Exception as e:
        traceback.print_exc()
        out = {'answer': 'Sorry, the assistant is unavailable right now. '
                         'Please try again in a minute.',
               'sources': [], 'pending_action': None}
        log_event('error', question, '', type(e).__name__)
    secs = time.perf_counter() - t0
    st.session_state.messages.append({'role': 'assistant',
                                      'content': out['answer'],
                                      'sources': out.get('sources', []),
                                      'question': question})
    st.session_state.pending = out.get('pending_action')
    log_event('answer', question, out['answer'], f'{secs:.2f}s')
    usage = out.get('usage')
    if usage:
        log_event('usage', extra=f"{usage['in']}/{usage['out']}/{usage['steps']}")
    st.rerun()
