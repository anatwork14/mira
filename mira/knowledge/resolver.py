"""Direct evidence-backed software identity; graph reachability never conveys trust."""
import json
from urllib.parse import urlsplit
from mira.contracts import DownloadFeatures, EntityResolutionResult
from mira.retrieval import normalize_key


class EntityResolver:
    def __init__(self,store):
        self.store=store

    def resolve(self,url,*,scope,now,download=None):
        if not scope or scope=='*':
            raise ValueError('concrete scope required')
        canonical=normalize_key('url:'+url).split(':',1)[1]
        parsed=urlsplit(canonical)
        host=parsed.hostname
        result=EntityResolutionResult(canonical_host=host,canonical_url=canonical)
        download=download or DownloadFeatures()
        if not isinstance(download,DownloadFeatures):
            download=DownloadFeatures.model_validate(download)
        keys=['domain:'+host,'origin:'+normalize_key('origin:'+parsed.scheme+'://'+parsed.netloc).split(':',1)[1],'url:'+canonical]
        artifact=None
        if download.artifact_sha256:
            artifact=normalize_key('artifact:sha256:'+download.artifact_sha256)
            keys.append(artifact)
        candidates={}
        with self.store._lock:
            # Metadata exists only when updater/importer have been initialized.
            if not self.store.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='knowledge_metadata'").fetchone():
                return result
            rows=self.store.db.execute("SELECT e.id,e.verified,m.payload FROM evidence e JOIN knowledge_metadata m ON m.evidence_id=e.id WHERE e.scope IN (?, '*') AND e.observed_at<=? AND e.expires_at>? ORDER BY e.id",(scope,now,now)).fetchall()
            for row in rows:
                meta=json.loads(row['payload']).get('metadata',{})
                listing=meta.get('listing')
                if not listing:
                    continue
                eid=row['id']
                # No multi-hop official/identity inference. Only direct source -> software edges.
                matches=[]
                for key in keys:
                    matches.extend(dict(edge) for edge in self.store.db.execute("SELECT src,dst,relation FROM edge WHERE evidence_id=? AND src=? AND dst=? AND relation IN ('DISTRIBUTES','OFFICIAL_SOURCE_FOR','VERSION_OF')",(eid,key,listing['software_id'])))
                name_match=bool(download.declared_product and download.declared_product.casefold()==listing['name'].casefold())
                if not matches and not name_match:
                    continue
                candidate=candidates.setdefault(listing['software_id'],dict(items=[],eids=[],matches=[]))
                candidate['items'].append((listing,bool(row['verified'])))
                candidate['eids'].append(eid)
                candidate['matches'].extend((edge,listing,bool(row['verified'])) for edge in matches)
        result.candidate_ids=sorted(candidates)
        result.evidence_ids=sorted({eid for c in candidates.values() for eid in c['eids']})
        if not candidates:
            return result
        # An exact artifact digest can disambiguate a multi-product/CDN host.
        digest_ids={sid for sid,c in candidates.items() if any(edge['src']==artifact and edge['relation']=='VERSION_OF' and verified and listing['verified'] for edge,listing,verified in c['matches'])}
        url_ids={sid for sid,c in candidates.items() if any(edge['src']=='url:'+canonical and edge['relation']=='OFFICIAL_SOURCE_FOR' and verified and listing['verified'] for edge,listing,verified in c['matches'])}
        selected=(next(iter(digest_ids)) if len(digest_ids)==1 else None if len(digest_ids)>1
                  else next(iter(url_ids)) if len(url_ids)==1 else next(iter(candidates)) if len(candidates)==1 else None)
        if selected is None:
            return result
        candidate=candidates[selected]
        direct=[(edge,item,verified) for edge,item,verified in candidate['matches']]
        if not direct:
            result.resolution_method='lexical_candidate'
            return result
        result.software_id=selected
        result.resolution_method='exact'
        listings=[item for item,verified in candidate['items']]
        names={i['name'] for i in listings}
        publishers={i['publisher'] for i in listings}
        result.software_name=next(iter(names)) if len(names)==1 else 'UNKNOWN'
        result.publisher=next(iter(publishers)) if len(publishers)==1 else 'UNKNOWN'
        official=[(edge,item) for edge,item,verified in direct if verified and item['verified'] and edge['relation']=='OFFICIAL_SOURCE_FOR' and
                  (edge['src'].startswith('url:') or item['hosting']=='dedicated')]
        result.official_source=bool(official) and (len(candidates)==1 or url_ids=={selected})
        artifact_matches=[item for edge,item,verified in direct if artifact and edge['src']==artifact and edge['relation']=='VERSION_OF' and verified and item['verified']]
        result.identity_verified=bool(artifact_matches or result.official_source)
        versions={item['version'] for item in artifact_matches if item['version']!='UNKNOWN'}
        if len(versions)==1:
            result.resolved_version=versions.pop()
        # Declared product/version and redirects never establish verified identity.
        return result
