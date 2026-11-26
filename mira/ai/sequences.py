"""Bounded sliding-window sequence suspicions; no incident or causal proof claims.

Reason codes below are exact upstream feature tags, never substrings in prose.
Callers supply isolated session IDs; IP/host proximity cannot establish a session.
"""
from collections import defaultdict
import threading
from mira.contracts import ObservationEvent, TemporalSignal, Direction, Decision


class SequenceDetector:
    def __init__(self,*,window_seconds=300,signal_ttl=120,max_events=256,max_sessions=256):
        if not 1<=window_seconds<=3600 or not 1<=signal_ttl<=300 or not 2<=max_events<=4096 or not 1<=max_sessions<=4096:
            raise ValueError('invalid sequence budget')
        self.window=window_seconds; self.ttl=signal_ttl
        self.max_events=max_events; self.max_sessions=max_sessions
        self._events={}; self._lock=threading.RLock()

    def observe(self,event,*,now):
        event=ObservationEvent.model_validate(event)
        if not event.event_id or not event.flow_id or not event.session_id or event.session_id.upper() in {'UNKNOWN','MISSING'} or not 0<=event.observed_at<event.expires_at:
            raise ValueError('isolated session and valid event required')
        with self._lock:
            for session in list(self._events):
                self._events[session]={id:e for id,e in self._events[session].items() if e.observed_at>=now-self.window and e.expires_at>now}
                if not self._events[session]: del self._events[session]
            if not event.observed_at<=now<event.expires_at or event.observed_at<now-self.window:
                return []
            if event.session_id not in self._events and len(self._events)>=self.max_sessions:
                oldest=min(self._events,key=lambda s:max(e.observed_at for e in self._events[s].values()))
                del self._events[oldest]
            session=self._events.setdefault(event.session_id,{})
            if event.event_id in session and session[event.event_id]!=event:
                raise ValueError('conflicting event replay')
            session[event.event_id]=event.model_copy(deep=True)
            ordered=sorted(session.values(),key=lambda e:(e.observed_at,e.event_id))[-self.max_events:]
            self._events[event.session_id]={e.event_id:e for e in ordered}
            return self._detect(event.session_id,ordered,now)

    def _detect(self,session,events,now):
        signals=[]
        def emit(pattern,selected,severity='MEDIUM'):
            # One observation per flow, so multiple nodes on one flow cannot inflate thresholds.
            flows=list(dict.fromkeys(e.flow_id for e in selected))
            expiry=min(min(e.expires_at,e.observed_at+self.window) for e in selected)
            expiry=min(expiry,max(e.observed_at for e in selected)+self.ttl)
            if len(flows)>=2 and expiry>now:
                signals.append(TemporalSignal(pattern_id=pattern,session_id=session,severity=severity,evidence_flow_ids=flows,
                    summary='Sequence suspicion from explicit observations; temporal proximity does not establish causality or a confirmed incident.',
                    observed_at=max(e.observed_at for e in selected),expires_at=expiry))
        def pairs(first,second,pattern):
            for b in reversed(events):
                if second(b):
                    a=next((a for a in reversed(events) if a.observed_at<b.observed_at and a.flow_id!=b.flow_id and first(a)),None)
                    if a:
                        emit(pattern,[a,b],'HIGH'); break
        tags=lambda e:set(e.reason_codes)
        pairs(lambda e:e.direction==Direction.RESPONSE and bool(tags(e)&{'SUSPICIOUS_INBOUND','PHISHING','PROMPT_INJECTION'}),
              lambda e:e.direction==Direction.REQUEST and bool(tags(e)&{'SENSITIVE_TRANSFER','SECRET_EXPOSURE'}),'INBOUND_TO_SENSITIVE_TRANSFER')
        pairs(lambda e:e.node_type=='DOWNLOAD' and 'UNVERIFIED_DOWNLOAD' in tags(e),
              lambda e:bool(tags(e)&{'SUSPICIOUS_NETWORK','MALICIOUS_INDICATOR'}),'DOWNLOAD_TO_SUSPICIOUS_NETWORK')
        for pattern,predicate,threshold in [
            ('REPEATED_POLICY_VIOLATIONS',lambda e:e.decision in {Decision.DENY,Decision.WARN},3),
            ('RAPID_UNSEEN_DESTINATIONS',lambda e:'UNSEEN_DESTINATION' in tags(e),4),
            ('REPEATED_SUSPICIOUS_REDIRECTS',lambda e:'SUSPICIOUS_REDIRECT' in tags(e),3)]:
            selected=list({e.flow_id:e for e in events if predicate(e)}.values())
            if pattern=='RAPID_UNSEEN_DESTINATIONS':
                selected=list({e.canonical_host:e for e in selected if e.canonical_host}.values())
                selected=[e for e in selected if e.observed_at>=now-min(self.window,60)]
            if len(selected)>=threshold:
                emit(pattern,selected[-threshold:])
        return signals
