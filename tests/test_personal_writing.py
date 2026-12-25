import json
import pytest
from fake_checker import agree
from accuratejob.config import Settings
from accuratejob.personal_writing import CHECK, PersonalWriter, WritingRequest, VoiceStore, LocalModels

TEXT = 'I built a reporting tool with my team and checked the results carefully before sharing them with colleagues for review.'

class Models:
    models = {'content': 'A', 'voice': 'B'}
    def __init__(self, failure=False, draft=TEXT, missing=None):
        self.calls = []
        self.failure, self.draft, self.missing = failure, draft, missing or []
    def call(self, role, system, payload):
        self.calls.append(role)
        if role == 'voice':
            if self.failure:
                raise RuntimeError('Voice unavailable')
            return TEXT
        if system == CHECK:
            return json.dumps(agree(payload))
        return json.dumps({'draft': self.draft, 'missing_information': self.missing})


def writer(tmp_path, models):
    obj = PersonalWriter(Settings({'paths': {'output_dir': str(tmp_path)}}), models)
    obj.store.import_sample(TEXT, 'application_answer', 'email.txt', confirmed_original=True)
    return obj


def request():
    return WritingRequest('Describe your project', TEXT, {'story:1': TEXT}, 20, 30, 2)


def test_two_roles_and_persistence(tmp_path):
    model = Models()
    obj = writer(tmp_path, model)
    result = obj.generate(request())
    assert result['status'] == 'ready_for_review'
    assert model.calls == ['content', 'voice', 'voice']          # all sentences are the writer's own: nothing to ask the checker
    assert len(result['candidates']) == 2
    assert all(c['needs_review'] for c in result['candidates'])
    assert json.loads(__import__('pathlib').Path(result['record_path']).read_text())['request_id'] == result['request_id']


def test_failure_preserves_draft(tmp_path):
    result = writer(tmp_path, Models(failure=True)).generate(request())
    assert result['status'] == 'failed' and result['draft'] == TEXT
    assert result['failed_stage'] == 'transforming'


def test_missing_facts_or_bad_content_never_reaches_voice(tmp_path):
    for model, state in [(Models(missing=['Why did you choose this?']), 'needs_input'),
                         (Models(draft=TEXT + ' The board praised it.'), 'needs_review')]:
        result = writer(tmp_path, model).generate(request())
        assert result['status'] == state
        assert 'voice' not in model.calls


def test_feedback_consent_and_original_corpus(tmp_path):
    obj = writer(tmp_path, Models())
    result = obj.generate(request())
    chosen = result['candidates'][0]['candidate_id']
    obj.store.feedback(result, chosen_id=chosen, edited_text='My own substantial rewrite')
    assert obj.store.export_training() == []
    obj.store.feedback(result, chosen_id=chosen, edited_text='My own substantial rewrite', use_for_learning=True)
    assert len(obj.store.export_training()) == 1
    assert len(obj.store.retrieve('rewrite', 'application_answer')) == 1
    obj.store.feedback(result, chosen_id=chosen, edited_text='My own substantial rewrite', use_for_learning=False)
    assert obj.store.export_training() == []
    with pytest.raises(ValueError):
        obj.store.feedback(result, chosen_id='unknown')


def test_remote_backend_rejected_and_validation(tmp_path):
    with pytest.raises(ValueError):
        LocalModels(Settings({'personal_writing': {'voice': {'host': 'https://example.com'}}}))
    req = request()
    req.max_words = 10
    with pytest.raises(ValueError):
        req.validate()
    assert PersonalWriter(Settings({'paths': {'output_dir': str(tmp_path)}}), Models()).generate(request())['status'] == 'needs_input'
