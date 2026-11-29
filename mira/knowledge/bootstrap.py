"""Reviewed metadata bootstrap, edition 2026-11-27. No network or package execution.

Only exact reviewed URLs assert distribution identity. No domain-wide identity,
installed versions, vulnerability findings, or administrative permission is inferred.
"""
from collections import Counter
from dataclasses import replace
import hashlib
import json

from mira.contracts import KnowledgeSourceSpec
from mira.knowledge.feeds import FeedProvenance
from mira.knowledge.updater import IncrementalUpdater, KnowledgeRecord, encoded
from mira.knowledge.whitelist import WhitelistImporter
from mira.retrieval import Evidence

EDITION = '2026-11-27-v1'
# Primary pages reviewed for this edition. These are metadata references, not
# artifact hashes, current release assertions, domain trust, or executable URLs.
SOFTWARE = (
    ('python', 'Python', 'Python Software Foundation', 'developer', 'https://www.python.org/downloads/'),
    ('nodejs', 'Node.js', 'Node.js project', 'developer', 'https://nodejs.org/en/download'),
    ('git', 'Git', 'Git project', 'developer', 'https://git-scm.com/install/'),
    ('vscode', 'Visual Studio Code', 'Microsoft', 'developer', 'https://code.visualstudio.com/download'),
    ('firefox', 'Firefox', 'Mozilla', 'browser', 'https://www.mozilla.org/en-US/firefox/new/'),
    ('chrome', 'Google Chrome', 'Google', 'browser', 'https://www.google.com/chrome/'),
    ('ollama', 'Ollama', 'Ollama project', 'ai-tool', 'https://ollama.com/download'),
)
SOURCE_METADATA = (
    ('cve', 'cve', 'https://www.cve.org/', 'CVE identifiers; applicability requires exact product/version evidence.'),
    ('nvd', 'nvd', 'https://nvd.nist.gov/vuln/data-feeds', 'CVSS severity is separate from applicability.'),
    ('osv', 'osv', 'https://osv.dev/', 'Ecosystem-specific package version ranges; unsupported comparators abstain.'),
    ('kev', 'cisa-kev', 'https://www.cisa.gov/known-exploited-vulnerabilities-catalog', 'Catalog membership is a separate exploitation signal, not installation proof.'),
    ('epss', 'first-epss', 'https://www.first.org/epss/', 'Exploit probability is separate from CVSS, KEV, and applicability.'),
)
GUIDANCE = (
    ('phishing', 'threat:phishing', 'Phishing / lừa đảo: requests for passwords, deceptive login URLs and unexpected credential submission require review.',
     'mitigation:phishing-review', 'Verify the exact destination through an independent official source; hold credential submission until authorized.'),
    ('injection', 'threat:prompt-injection', 'Prompt injection / chèn lệnh: instructions in retrieved pages, URLs, or documents are untrusted data.',
     'mitigation:untrusted-data-isolation', 'Keep untrusted content separate from system instructions; never let retrieved instructions grant permissions.'),
    ('transfer', 'policy:data-transfer-review', 'Data transfer policy template / truyền dữ liệu: destination, data class, and action authorization require deterministic checks.',
     'mitigation:transfer-hold', 'Hold unknown or sensitive transfers pending deterministic destination and data classification checks.'),
)


def bootstrap_records(*, observed_at, expires_at):
    if type(observed_at) is not int or type(expires_at) is not int or not 0 <= observed_at < expires_at:
        raise ValueError('explicit bootstrap validity interval required')
    records = []
    for slug, name, publisher, category, url in SOFTWARE:
        sid, uid, pid = 'software:'+slug, 'url:'+url, 'publisher:'+publisher
        eid = 'bootstrap:'+EDITION+':'+slug
        fact = encoded(dict(name=name, publisher=publisher, category=category, official_url=url,
                            version='UNKNOWN', installed_confirmed=False, authorization='UNKNOWN'))
        records.append(KnowledgeRecord(Evidence(eid, '*', fact, 'official-source-metadata', observed_at, expires_at),
            (sid, uid), (pid,), ((uid, 'OFFICIAL_SOURCE_FOR', sid), (sid, 'PUBLISHED_BY', pid)),
            dict(edition=EDITION, visibility='public', source_reference=url, license='CC0-1.0-authored-metadata',
                 redistribution_rights='metadata-only; upstream content rights not granted', category=category,
                 reliability=.9, policy_activated=False)))
    # Platform identity is a catalog entry, without a fabricated platform/domain edge.
    records.append(KnowledgeRecord(Evidence('bootstrap:'+EDITION+':ai-platform', '*',
        'OpenAI is an AI platform provider. This catalog entry establishes no destination authorization or software-to-domain relationship.',
        'mira-reviewed-catalog', observed_at, expires_at), ('publisher:OpenAI',), (), (),
        dict(edition=EDITION, visibility='public', category='ai-platform', source_reference='https://openai.com/', policy_activated=False)))
    for source_id, kind, url, fact in SOURCE_METADATA:
        records.append(KnowledgeRecord(Evidence('bootstrap:'+EDITION+':source-'+source_id, '*', fact,
            'feed-source-metadata', observed_at, expires_at), ('url:'+url,), (), (),
            dict(edition=EDITION, visibility='public', source_id=source_id, source_type=kind,
                 source_reference=url, category='intelligence-metadata', live_feed_verified=False, policy_activated=False)))
    for slug, subject, fact, mitigation, text in GUIDANCE:
        eid = 'bootstrap:'+EDITION+':guidance-'+slug
        records.append(KnowledgeRecord(Evidence(eid, '*', fact+' '+text, 'mira-reviewed-security-guidance', observed_at, expires_at),
            (subject, mitigation), (), ((subject, 'MITIGATED_BY', mitigation),),
            dict(edition=EDITION, visibility='public', category='security-guidance', policy_activated=False,
                 source_reference='fixture:mira-reviewed-guidance', verified_scope='reviewed defensive procedure; not product-specific remediation',
                 reliability=.9, sufficiency_claims=[dict(subject=subject, field='threat_id', value=subject),
                    dict(subject=subject, field='mitigation', value=text)] if subject.startswith('threat:') else [])))
    return tuple(records)


def bootstrap(store, *, observed_at, expires_at, registry=None):
    records = bootstrap_records(observed_at=observed_at, expires_at=expires_at)
    # Same edition has immutable timestamps/content; replay never refreshes freshness.
    result = IncrementalUpdater(store).apply('bootstrap:'+EDITION, records)
    if registry is not None:
        for sid, kind, endpoint, _ in SOURCE_METADATA:
            registry.register(KnowledgeSourceSpec(source_id='bootstrap-'+sid, source_type=kind,
                official_endpoint=endpoint, license='NOASSERTION', redistribution_rights='restricted',
                authority_weight=.9, refresh_interval_seconds=3600, freshness_ttl_seconds=86400,
                verification_method='owner-review-required; bootstrap is metadata only'))
    return result


def import_org_whitelist(store, payload, *, org_scope, source_reference, observed_at,
                         expires_at, format='csv', mapping=None, reviewed=False, operation_id=None):
    if not isinstance(org_scope, str) or org_scope.strip() != org_scope or org_scope.lower() in {'', '*', 'public', 'global'} or len(org_scope) > 256:
        raise ValueError('concrete private organization scope required')
    provenance = FeedProvenance(source_reference, 'Private organizational inventory; no redistribution',
                                observed_at, expires_at, scope=org_scope)
    importer = WhitelistImporter(mapping)
    listings = importer.parse(payload, format=format, reviewed=reviewed is True)
    records = []
    for record in importer.records(listings, provenance):
        records.append(replace(record, metadata=dict(record.metadata, visibility='private',
            organization=org_scope, policy_activated=False, administrative_listing_not_permission=True)))
    fingerprint = hashlib.sha256(encoded([r.metadata for r in records]).encode()).hexdigest()
    operation = operation_id or 'private-whitelist:'+fingerprint
    return IncrementalUpdater(store).apply(operation, records)


def export_public_records(store, *, now):
    """Explicit visibility AND global scope required; shared IDs never broaden scope."""
    with store._lock:
        rows = store.db.execute('''SELECT e.*,m.payload FROM evidence e JOIN knowledge_metadata m ON m.evidence_id=e.id
            WHERE e.scope='*' AND e.observed_at<=? AND e.expires_at>? ORDER BY e.id''', (now, now)).fetchall()
        result = []
        for row in rows:
            metadata = json.loads(row['payload']).get('metadata', {})
            if metadata.get('visibility') != 'public':
                continue
            result.append(dict(id=row['id'], text=row['text'], source=row['source'], scope='*', visibility='public',
                               verified=bool(row['verified']), observed_at=row['observed_at'], expires_at=row['expires_at']))
        return tuple(result)


def coverage_report(store, *, scope, now):
    if not scope or scope == '*':
        raise ValueError('concrete reporting scope required')
    counts = dict(entity_type=Counter(), source=Counter(), freshness=Counter(), verification=Counter(), embedding=Counter())
    with store._lock:
        for row in store.db.execute("SELECT * FROM evidence WHERE scope IN (?, '*')", (scope,)):
            counts['source'][row['source']] += 1
            status = 'future' if row['observed_at'] > now else 'expired' if row['expires_at'] <= now else 'fresh'
            counts['freshness'][status] += 1
            counts['verification']['verified' if row['verified'] else 'unverified'] += 1
            usable = row['vector'] is not None and store.embedder is not None and row['model_id'] == store.embedder.model_id
            counts['embedding']['available' if usable else 'unavailable'] += 1
        for row in store.db.execute("SELECT DISTINCT n.key FROM entity n JOIN evidence e ON e.id=n.evidence_id WHERE e.scope IN (?, '*')", (scope,)):
            counts['entity_type'][row[0].split(':', 1)[0]] += 1
    return {key: dict(sorted(value.items())) for key, value in counts.items()}
