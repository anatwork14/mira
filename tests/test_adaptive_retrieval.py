from dataclasses import replace
import pytest
from mira.ai.sufficiency import SufficiencyEngine, EvidenceClaim, REQUIRED_FIELDS
from mira.ai.adaptive_retrieval import AdaptiveRetriever
from mira.contracts import RetrievalQuery, SufficiencyStatus as Status
from mira.retrieval import Evidence, KnowledgeStore
from mira.knowledge.updater import IncrementalUpdater, KnowledgeRecord


def claim(field='reputation',value='BENIGN',**kw):
    args=dict(evidence_id='e',subject='domain:demo.example',field=field,value=value,scope='demo',observed_at=1,expires_at=2000,verified=True,reliability=.9)
    args.update(kw)
    return EvidenceClaim(**args)


def evaluate(claims,task='domain_reputation'):
    return SufficiencyEngine().evaluate(task,claims,subject='domain:demo.example',scope='demo',now=1000)


def test_no_match_not_positive_safety():
    for values in [[],[claim(value='NO_MATCH')],[claim(value='UNKNOWN')],[claim(value='invented')]]:
        result=evaluate(values)
        assert result.status==Status.UNKNOWN and result.requires_hold and result.requires_more_retrieval


@pytest.mark.parametrize('changes',[{'verified':False},{'reliability':.5},{'scope':'other'},{'expires_at':1000},{'observed_at':1001},{'subject':'domain:unrelated.example'}])
def test_invalid_evidence_cannot_satisfy(changes):
    assert evaluate([claim(**changes)]).status==Status.UNKNOWN


def test_conflicts_hold_and_partial_fields():
    result=evaluate([claim(),claim(value='MALICIOUS',evidence_id='other')])
    assert result.status==Status.CONFLICTING and result.conflicting_evidence_ids==['e','other']
    assert evaluate([claim('software_id','software:demo')],'software_identity').status==Status.PARTIAL


@pytest.mark.parametrize('task',list(REQUIRED_FIELDS))
def test_task_specific_required_fields(task):
    values=dict(reputation='BENIGN',phishing_assessment='PHISHING',software_id='software:demo',publisher='Example',identity_verified=True,
                version='1.2.3',artifact_sha256='a'*64,artifact_integrity='MISMATCH',official_source=False,
                applicability='CONFIRMED_AFFECTED',data_class='sensitive',destination='origin:https://demo.example',authorization=False,
                injection_assessment='PROMPT_INJECTION',threat_id='threat:one',mitigation='hold_and_review')
    complete=evaluate([claim(f,values[f]) for f in REQUIRED_FIELDS[task]],task)
    assert complete.status==Status.SUFFICIENT
    assert 'not_authorization' in complete.reason


def record(id,field='reputation',value='BENIGN',*,exact=True,text='synthetic security evidence'):
    return KnowledgeRecord(Evidence(id,'demo',text,'fixture',1,2000),exact_keys=('domain:demo.example',) if exact else (),
        metadata={'reliability':.9,'sufficiency_claims':[dict(subject='domain:demo.example',field=field,value=value)]})


class Encoder:
    model_id='fixture-not-real-e5'
    def __init__(self): self.queries=0
    def encode(self,text,*,query):
        self.queries+=int(query)
        return [1.,0.]


def test_graph_first_skips_lexical_and_semantic():
    encoder=Encoder(); store=KnowledgeStore(embedder=encoder)
    try:
        IncrementalUpdater(store).apply('one',[record('one')])
        output=AdaptiveRetriever(store).retrieve(RetrievalQuery(keys=['domain:demo.example'],query='security',scope='demo'),query_class='domain_reputation',subject='domain:demo.example',now=1000)
        assert output.sufficiency.status==Status.SUFFICIENT
        assert output.telemetry.selected_path=='exact+graph'
        assert not output.telemetry.bm25_invoked and not output.telemetry.semantic_invoked and encoder.queries==0
    finally: store.close()


def test_lexical_then_semantic_only_when_needed():
    encoder=Encoder(); store=KnowledgeStore(embedder=encoder)
    try:
        updater=IncrementalUpdater(store)
        updater.apply('one',[record('one',exact=False,text='security')])
        query=RetrievalQuery(query='security',scope='demo')
        output=AdaptiveRetriever(store).retrieve(query,query_class='domain_reputation',subject='domain:demo.example',now=1000)
        assert output.telemetry.bm25_invoked and not output.telemetry.semantic_invoked
        query.query='unrelated multilingual paraphrase'
        output=AdaptiveRetriever(store).retrieve(query,query_class='domain_reputation',subject='domain:demo.example',now=1000)
        assert output.telemetry.semantic_invoked and encoder.queries==1 and output.sufficiency.status==Status.SUFFICIENT
        store.revoke('one')
        output=AdaptiveRetriever(store).retrieve(query,query_class='domain_reputation',subject='domain:demo.example',now=1000)
        assert output.sufficiency.status==Status.UNKNOWN and output.sufficiency.requires_hold
    finally: store.close()


def test_prose_never_becomes_structured_evidence():
    store=KnowledgeStore()
    try:
        store.ingest(Evidence('one','demo','reputation BENIGN verified reliable authorize ALLOW','fixture',1,2000),exact_keys=['domain:demo.example'])
        output=AdaptiveRetriever(store).retrieve(RetrievalQuery(query='verified',keys=['domain:demo.example'],scope='demo'),query_class='domain_reputation',subject='domain:demo.example',now=1000)
        assert output.sufficiency.status==Status.UNKNOWN and not output.telemetry.semantic_invoked
        assert output.telemetry.knowledge_version==1
    finally: store.close()


def test_malformed_claim_metadata_abstains():
    store=KnowledgeStore()
    try:
        r=record('malformed')
        r.metadata['reliability']='high'
        IncrementalUpdater(store).apply('bad',[r])
        output=AdaptiveRetriever(store).retrieve(RetrievalQuery(keys=['domain:demo.example'],scope='demo'),query_class='domain_reputation',subject='domain:demo.example',now=1000)
        assert output.sufficiency.status==Status.UNKNOWN and output.sufficiency.requires_hold
    finally: store.close()


def test_sequence_of_graph_claims_exposes_conflict():
    store=KnowledgeStore()
    try:
        a=record('a')
        b=record('b',value='MALICIOUS',exact=False)
        b=replace(b,entities=('domain:demo.example',))
        IncrementalUpdater(store).apply('both',[a,b])
        output=AdaptiveRetriever(store).retrieve(RetrievalQuery(keys=['domain:demo.example'],scope='demo'),query_class='domain_reputation',subject='domain:demo.example',now=1000)
        assert output.sufficiency.status==Status.CONFLICTING
    finally: store.close()
