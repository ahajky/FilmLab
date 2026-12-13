import base64
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import tempfile
import threading
import unittest
from PIL import Image
from filmlab.web import make_server
from filmlab.rgb import match_rgb
from filmlab.monochrome import match_monochrome


def data_url(im):
    out=BytesIO();im.save(out,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(out.getvalue()).decode()


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory=tempfile.TemporaryDirectory()
        cls.server=make_server(0,cls.directory.name)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join();cls.directory.cleanup()

    def request(self,path,data=None):
        connection=HTTPConnection('127.0.0.1',self.server.server_port,timeout=10)
        connection.request('POST' if data is not None else 'GET',path,
            json.dumps(data) if data is not None else None,{'Content-Type':'application/json'})
        result=connection.getresponse();body=result.read();code=result.status;connection.close()
        return code,body

    def fixture(self):
        a=Image.new('RGB',(2,2));a.putdata([(0,10,20),(60,80,100),(120,40,210),(255,255,255)])
        b=Image.new('RGB',(3,1));b.putdata([(20,30,40),(100,120,90),(220,230,210)])
        code,body=self.request('/api/session',{'input':data_url(a),'reference':data_url(b)})
        self.assertEqual(code,200)
        return a,b,json.loads(body)['session']

    def test_ui_assets_and_empty_samples(self):
        for path in ['/','/app.js','/style.css']:
            code,body=self.request(path);self.assertEqual(code,200);self.assertTrue(body)
        self.assertEqual(json.loads(self.request('/api/samples')[1]),[])
        self.assertEqual(self.request('/../pyproject.toml')[0],404)

    def test_modes_and_strength_match_core(self):
        a,b,key=self.fixture()
        for mode,matcher in [('rgb',match_rgb),('monochrome',match_monochrome)]:
            for alpha in [0,.37,1]:
                code,body=self.request('/api/render',{'session':key,'mode':mode,'alpha':alpha})
                self.assertEqual(code,200)
                record=json.loads(body)
                im=Image.open(BytesIO(base64.b64decode(record['image'].split(',')[1])))
                self.assertEqual(im.tobytes(),matcher(a,b,alpha)[0].tobytes())
                self.assertEqual(record['filename'],f'filmlab-{mode}-{alpha:.2f}.png')
                self.assertTrue(im.info.get('icc_profile'))

    def test_invalid_parameters_and_missing_session(self):
        _,_,key=self.fixture()
        for mode,alpha in [('rgb',-1),('rgb',2),('invalid',.5)]:
            self.assertEqual(self.request('/api/render',{'session':key,'mode':mode,'alpha':alpha})[0],400)
        self.assertEqual(self.request('/api/render',{'session':'missing','mode':'rgb','alpha':0})[0],400)

    def test_invalid_upload(self):
        self.assertEqual(self.request('/api/session',{'input':'bad','reference':'bad'})[0],400)
        a=Image.new('RGBA',(2,2));url=data_url(a)
        self.assertEqual(self.request('/api/session',{'input':url,'reference':url})[0],400)


class SampleSelectionTests(unittest.TestCase):
    def test_archived_references_and_yellow_character_are_not_served(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'data/inputs').mkdir(parents=True)
            archive=root/'data/archive/old';archive.mkdir(parents=True)
            for path in [root/'data/photo_new.jpg',root/'data/inputs/character_yellow.jpg',archive/'pexels-old.jpg']:
                Image.new('RGB',(2,2)).save(path)
            server=make_server(0,root)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                connection=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                connection.request('GET','/api/samples');response=connection.getresponse()
                samples=json.loads(response.read());connection.close()
                self.assertEqual([item['name'] for item in samples],['photo_new.jpg'])
            finally:
                server.shutdown();server.server_close();thread.join()
