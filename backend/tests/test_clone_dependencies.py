import asyncio
import functools
import gzip
import json
import threading
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from types import SimpleNamespace

from Cliene.clone.dependencies import public_flags_read


def request(body,**overrides):
    return SimpleNamespace(**{'method':'POST','resource_type':'fetch','url':'https://site.test/relay/flags?v=2',
                              'headers':{},'post_data_buffer':body,**overrides})


def test_only_bounded_documented_public_flags_reads_are_classified():
    body=json.dumps({'token':'phc_'+'a'*24,'distinct_id':'anonymous','groups':{}}).encode()
    assert public_flags_read(request(body))
    assert public_flags_read(request(gzip.compress(body)))
    for candidate in (request(body,method='GET'),request(body,url='https://site.test/capture?v=2'),
                      request(body,headers={'authorization':'Bearer private'}),
                      request(body.replace(b'phc_',b'secret_')),
                      request(body[:-1]+b',"delete":true}'),
                      request(gzip.compress(b'a'*1000000))):
        assert not public_flags_read(candidate)


def test_flags_dependency_warning_does_not_hide_writes_or_model_errors(tmp_path):
    from playwright.async_api import async_playwright
    from Cliene.build.runtime import LocalBuildRuntime
    payload=json.dumps({'api_key':'phc_'+'a'*24,'distinct_id':'anonymous'})
    (tmp_path/'index.html').write_text('<h1>Frontend</h1><script>const body='+json.dumps(payload)+""";
fetch('/relay/flags?v=2',{method:'POST',body});fetch('/write',{method:'POST',body});
setTimeout(()=>{throw Error('model failed')},50);</script>""")
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self,*_):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    async def run():
        async with async_playwright()as pw:
            b=await pw.chromium.launch()
            try:
                page=await b.new_page();runtime=LocalBuildRuntime(tmp_path/'ws',headed=False)
                s=runtime._s('flags');s.source_snapshot=True
                runtime._listen_errors(s,page,s.console_errors)
                await page.goto(f'http://127.0.0.1:{server.server_port}/',wait_until='networkidle')
                return s.console_errors,s.network_warnings
            finally:await b.close()
    try:errors,warnings=asyncio.run(run())
    finally:server.shutdown();server.server_close()
    assert any(w['kind']=='frontend-feature-flags-read'for w in warnings)
    assert not any('/relay/flags'in e for e in errors)
    assert any('/write'in e for e in errors)and any('model failed'in e for e in errors)
