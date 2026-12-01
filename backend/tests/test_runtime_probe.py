from pathlib import Path
import runpy
from unittest.mock import Mock
import pytest
from azure.core.exceptions import HttpResponseError
from test_embeddings import SETTINGS

CHECK = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/check-search-runtime.py'))['check']


def test_reader_probe(monkeypatch):
    settings = dict(SETTINGS, AZURE_AUTH_MODE='managed_identity',
                    AZURE_CLIENT_ID='00000000-0000-0000-0000-000000000001')
    client = Mock()
    client.get_document.return_value = {'kind': 'manifest'}
    client.search.return_value = [{'id': 'chunk'}]
    error = HttpResponseError(); error.status_code = 403
    client.upload_documents.side_effect = error
    monkeypatch.setitem(CHECK.__globals__, 'create_search', Mock(return_value=client))
    pause = Mock()
    client.get_document.side_effect = [error, {'kind': 'manifest'}]
    CHECK(settings, 'corpus-inactive', pause)
    pause.assert_called_once_with(15)
    assert client.upload_documents.call_args.args[0][0]['kind'] == 'permission-probe'
    for values, index in [(SETTINGS, 'corpus-inactive'), (settings, settings['AZURE_SEARCH_INDEX']),
                          (settings, 'other')]:
        with pytest.raises(ValueError): CHECK(values, index, pause)
    client.get_document.side_effect = None
    client.upload_documents.side_effect = None
    with pytest.raises(ValueError): CHECK(settings, 'corpus-inactive', pause)
    error.status_code = 429; client.upload_documents.side_effect = error
    with pytest.raises(HttpResponseError): CHECK(settings, 'corpus-inactive', pause)
    client.get_document.side_effect = error
    with pytest.raises(HttpResponseError): CHECK(settings, 'corpus-inactive', pause)
    error.status_code = 403
    with pytest.raises(HttpResponseError): CHECK(settings, 'corpus-inactive', pause)
