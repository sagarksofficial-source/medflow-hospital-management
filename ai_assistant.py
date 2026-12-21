"""OpenAI Responses API integration for administrative summaries."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AssistantError(Exception):
    """An assistant request could not be completed."""


def configured():
    return bool(os.environ.get('OPENAI_API_KEY', '').strip())


def generate_answer(question, snapshot):
    key = os.environ.get('OPENAI_API_KEY', '').strip()
    if not key:
        raise AssistantError('Set OPENAI_API_KEY and restart the app to enable the assistant.')
    payload = {
        'model': os.environ.get('OPENAI_MODEL', 'gpt-6.3-astra'),
        'instructions': (
            'You are a hospital operations assistant for a student demo. '
            'Answer administrative questions using only the supplied aggregate snapshot. '
            'For scheduling suggestions use only the listed available times. Follow the requested '
            'language. State when the snapshot cannot answer a question. Do not diagnose, recommend '
            'treatment, or make clinical decisions. Keep answers concise.'
        ),
        'input': json.dumps({'question': question, 'aggregate_snapshot': snapshot}),
        'max_output_tokens': 500,
    }
    request = Request(
        'https://api.openai.com/v1/responses',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urlopen(request, timeout=45) as response:
            result = json.load(response)
    except HTTPError as exc:
        if exc.code == 429:
            raise AssistantError('The AI service is rate limited or has reached its usage limit.') from None
        raise AssistantError('The AI service rejected the request. Check your API setup and model access.') from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise AssistantError('The AI service could not be reached. Please try again.') from None
    parts = [
        content.get('text', '')
        for item in result.get('output', []) if item.get('type') == 'message'
        for content in item.get('content', []) if content.get('type') == 'output_text'
    ]
    answer = '\n'.join(parts).strip()
    if not answer:
        raise AssistantError('The AI service returned no text. Please try again.')
    return answer
