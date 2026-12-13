import unittest
from PIL import Image
from filmlab.reference_mask import exclusion_mask
from filmlab.rgb import match_rgb,channel_diagnostics
from filmlab.monochrome import match_monochrome

class ReferenceMaskTests(unittest.TestCase):
    def test_excluded_values_are_not_replaced_with_black(self):
        ref=Image.new('RGB',(2,2),(80,90,100));ref.putpixel((1,1),(255,255,255))
        before=ref.tobytes();mask,info=exclusion_mask(ref,[(.5,.5,1,1)])
        for channel,value in zip(channel_diagnostics(ref,mask),(80,90,100)):
            self.assertEqual(sum(channel['counts']),3)
            self.assertEqual(channel['counts'][value],3)
            self.assertEqual(channel['counts'][0],0)
            self.assertEqual(channel['counts'][255],0)
        self.assertEqual(info['excluded_fraction'],.25)
        self.assertEqual(before,ref.tobytes())

    def test_masked_result_matches_clean_reference(self):
        source=Image.new('RGB',(2,2),(20,40,60))
        ref=Image.new('RGB',(2,2),(80,90,100));ref.putpixel((1,1),(255,255,255))
        mask,_=exclusion_mask(ref,[(.5,.5,1,1)])
        clean=Image.new('RGB',(3,1),(80,90,100))
        for matcher in [match_rgb,match_monochrome]:
            self.assertEqual(matcher(source,ref,.7,mask)[0].tobytes(),matcher(source,clean,.7)[0].tobytes())

    def test_no_mask_preserves_baseline(self):
        source=Image.new('RGB',(3,1));source.putdata([(10,50,90),(50,100,150),(200,250,240)])
        mask,info=exclusion_mask(source)
        self.assertEqual(info['excluded_pixels'],0)
        for matcher in [match_rgb,match_monochrome]:
            self.assertEqual(matcher(source,source,.7)[0].tobytes(),matcher(source,source,.7,mask)[0].tobytes())

    def test_overlap_and_nonempty_validation(self):
        im=Image.new('RGB',(10,10))
        mask,info=exclusion_mask(im,[(.5,.5,1,1),(.5,.5,1,1)])
        self.assertEqual(info['excluded_pixels'],25)
        for boxes in [[(0,0,1,1)],[(-.1,0,1,1)],[(.5,.5,.4,1)],[(0,0,float('nan'),1)]]:
            with self.assertRaises(ValueError):exclusion_mask(im,boxes)
        with self.assertRaises(ValueError):channel_diagnostics(im,Image.new('L',(10,10),80))

    def test_web_mask_parameter_reaches_output(self):
        from filmlab.web import make_server
        from http.client import HTTPConnection
        import threading,tempfile,json,base64
        from io import BytesIO
        def encode(im):
            f=BytesIO();im.save(f,format='PNG');return 'data:image/png;base64,'+base64.b64encode(f.getvalue()).decode()
        with tempfile.TemporaryDirectory() as directory:
            server=make_server(0,directory);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                def post(path,body):
                    c=HTTPConnection('127.0.0.1',server.server_port,timeout=10);c.request('POST',path,json.dumps(body),{'Content-Type':'application/json'})
                    r=c.getresponse();data=json.loads(r.read());c.close();self.assertEqual(r.status,200,data);return data
                src=Image.new('RGB',(2,2),(20,40,60));ref=Image.new('RGB',(2,2),(80,90,100));ref.putpixel((1,1),(255,255,255))
                session=post('/api/session',{'input':encode(src),'reference':encode(ref)})['session']
                result=post('/api/render',{'session':session,'mode':'rgb','alpha':1,'reference_exclusions':[[.5,.5,1,1]]})
                out=Image.open(BytesIO(base64.b64decode(result['image'].split(',')[1])))
                self.assertEqual(out.getpixel((0,0)),(80,90,100))
                self.assertEqual(result['reference_sampling']['excluded_pixels'],1)
            finally:server.shutdown();server.server_close();thread.join()
