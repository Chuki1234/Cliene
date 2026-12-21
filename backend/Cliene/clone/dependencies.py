"""Recognise a documented public SDK configuration read without exporting its payload.

PostHog /flags?v=2 evaluates flags using a public project token. It is POST-only but does not
mutate application data. Unknown POSTs, capture/event endpoints and authenticated requests remain
blocking. This identifies an unavailable dependency; it does not implement it or certify UI variants.
https://posthog.com/docs/api/flags
"""
from __future__ import annotations

import json
import re
import zlib
from urllib.parse import parse_qsl, urlsplit

LIMIT = 65536
FIELDS = {'token','api_key','distinct_id','$device_id','groups','person_properties','group_properties',
          'sent_at','timezone','disable_flags','evaluation_contexts','evaluation_environments',
          'flag_keys','flag_keys_to_evaluate','geoip_disable','config','anonymous_distinct_id',
          '$anon_distinct_id','group_property_keys_known_absent','person_property_keys_known_absent'}


def public_flags_read(request) -> bool:
    try:
        u=urlsplit(request.url);query=dict(parse_qsl(u.query,keep_blank_values=True))
        if (request.method!='POST' or request.resource_type not in ('fetch','xhr')
                or not u.path.rstrip('/').endswith('/flags') or query.get('v')!='2'
                or set(query)-{'v','config'} or request.headers.get('authorization')):
            return False
        data=request.post_data_buffer or b''
        if not data or len(data)>LIMIT:return False
        if data.startswith(b'\x1f\x8b'):
            decoder=zlib.decompressobj(wbits=31)
            data=decoder.decompress(data,LIMIT+1)
            if len(data)>LIMIT or not decoder.eof or decoder.unused_data:return False
        body=json.loads(data)
        if not isinstance(body,dict) or set(body)-FIELDS:return False
        key=body.get('api_key',body.get('token',''));identity=body.get('distinct_id')
        return (isinstance(key,str) and re.fullmatch(r'phc_[A-Za-z0-9_-]{12,256}',key)is not None
                and isinstance(identity,str) and 0<len(identity)<=300)
    except (ValueError,TypeError,UnicodeError,AttributeError,zlib.error,RecursionError):
        return False
