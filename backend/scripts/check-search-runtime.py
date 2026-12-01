"""Explicit live reader-role probe against a reviewed inactive generation only."""
import argparse
import os
import time
import uuid

from azure.core.exceptions import HttpResponseError
from bedrock_chat.search import create_search, search_settings


def check(settings, inactive_index, pause=time.sleep):
    _, active, *_ = search_settings(settings)
    if settings.get('AZURE_AUTH_MODE') != 'managed_identity' or inactive_index == active:
        raise ValueError('Use hosted managed identity and a distinct reviewed inactive index')
    if not inactive_index.startswith('corpus-'):
        raise ValueError('Use an owned inactive generation')
    client = create_search(dict(settings, AZURE_SEARCH_INDEX=inactive_index))
    for attempt in range(5):
        try:
            assert client.get_document('manifest')['kind'] == 'manifest'
            assert list(client.search(search_text='*', filter="kind eq 'chunk'", select=['id'], top=1))
            break
        except HttpResponseError as error:
            if error.status_code not in (401, 403) or attempt == 4:
                raise
            pause(15)
    # A misconfigured writer can leave this clearly synthetic probe in the inactive index.
    probe = dict(id='runtime-permission-probe-' + uuid.uuid4().hex, kind='permission-probe')
    try:
        client.upload_documents([probe])
    except HttpResponseError as error:
        if error.status_code == 403:
            return
        raise
    raise ValueError('Runtime write was not denied; stop activation and review roles/inactive index')


def main():
    parser = argparse.ArgumentParser(description='Live user-assigned identity probe; no embeddings or generation')
    parser.add_argument('--inactive-index', required=True)
    args = parser.parse_args()
    try:
        check(os.environ, args.inactive_index)
        print('Known-index document query succeeded; runtime write denied (403).')
        return 0
    except Exception:
        print('Runtime access probe failed. Stop activation; review identity, roles and inactive index. No automatic fallback.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
