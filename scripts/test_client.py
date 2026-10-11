"""Offline behavioral tests: no real CoolAPK writes or uploads."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests
from PIL import Image
import coolapk as c


class Response:
    def __init__(self,data=None,status=200):
        self.data=data or {}; self.status_code=status; self.ok=status<400
    def json(self): return self.data


class FakeWriter:
    uid='123'; secret_values=[]
    def __init__(self,result=None,error=None):
        self.result=result or {'data':{'id':'999'}}; self.error=error; self.calls=0
    def whoami(self): return {'uid':self.uid}
    def request(self,*args,**kwargs):
        self.calls+=1
        if self.error: raise self.error
        return self.result


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.creds=self.root/'credentials.json'
        c.save_json(self.creds,{'cookie':'SESSID=synthetic-session; uid=123; token=synthetic-private-token','ddid':'synthetic-ddid'})
        self.client=c.Client(self.creds)
        self.state_patch=mock.patch.object(c,'STATE',self.root/'state'); self.state_patch.start()
    def tearDown(self):
        self.state_patch.stop(); self.tmp.cleanup()

    def test_preview_never_connects_even_for_get_mutation(self):
        with mock.patch.object(c,'Client',return_value=self.client),mock.patch.object(self.client.session,'request',side_effect=AssertionError('network')) as req:
            with mock.patch('sys.argv',['coolapk','call','user-unfollow','--param','uid=456']),contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(c.main(),0)
            self.assertTrue(json.loads(out.getvalue())['dry_run']); req.assert_not_called()

    def test_correct_comment_query_and_multipart_message(self):
        op,q,b=c.contract('comment',{'id':'22','type':'reply','message':'hello & = 世界'})
        self.assertEqual(q,{'id':'22','type':'reply'}); self.assertEqual(b,{'message':'hello & = 世界'})
        self.assertEqual(op['method'],'POST')
        op,q,b=c.contract('message-send',{'uid':'456','message':'hello'})
        self.assertTrue(op['multipart']); self.assertEqual(q,{'uid':'456','quick_reply':'1'})
        self.assertIn('message_pic',b)

    def test_ddid_is_scoped_and_redirects_never_followed(self):
        self.assertNotIn('ddid=',self.client.headers('/v6/user/space')['Cookie'])
        self.assertIn('ddid=synthetic-ddid',self.client.headers('/v6/feed/reply')['Cookie'])
        with mock.patch.object(self.client.session,'request',return_value=Response(status=302)) as req:
            with self.assertRaises(c.CoolapkError) as error: self.client.call('feed',{'id':'1'})
            self.assertEqual(error.exception.category,'redirect')
            self.assertFalse(req.call_args.kwargs['allow_redirects']); self.assertEqual(req.call_count,1)

    def test_write_timeout_is_not_retried(self):
        with mock.patch.object(self.client.session,'request',side_effect=requests.Timeout()) as req:
            with self.assertRaises(c.CoolapkError) as error: self.client.call('user-follow',{'uid':'456'})
            self.assertEqual(error.exception.category,'unknown'); self.assertEqual(req.call_count,1)

    def test_http200_captcha_and_string_status_fail(self):
        for data,category in [({'code':403,'messageStatus':'err_request_captcha_v2'},'captcha'),({'status':'-1','message':'no'},'api')]:
            with mock.patch.object(self.client.session,'request',return_value=Response(data)) as req:
                with self.assertRaises(c.CoolapkError) as error: self.client.call('feed',{'id':'1'})
                self.assertEqual(error.exception.category,category); self.assertEqual(req.call_count,1)

    def test_article_models_and_offline_upload_preview(self):
        image=self.root/'photo.png'; Image.new('RGB',(12,7)).save(str(image))
        draft={'kind':'article','title':'标题','body':[{'type':'text','message':'第一段'},{'type':'image','path':str(image)},{'type':'text','message':'第二段'}]}
        with mock.patch.object(self.client.session,'request',side_effect=AssertionError('network')):
            preview=c.publish(self.client,draft)
        models=json.loads(preview['form']['message'])
        self.assertEqual([x['type'] for x in models],['text','image','text'])
        self.assertEqual(preview['form']['is_html_article'],'1'); self.assertEqual(preview['form']['pic'],'')
        self.assertEqual(preview['uploads'][0]['resolution'],'12x7')

    def test_publish_requires_id_and_blocks_unknown_resubmit(self):
        writer=FakeWriter({'data':{}}); draft={'kind':'feed','message':'test'}
        with self.assertRaises(c.CoolapkError) as error: c.publish(writer,draft,True)
        self.assertEqual(error.exception.category,'unknown')
        with self.assertRaises(c.CoolapkError) as error: c.publish(writer,draft,True,retry_failed=True)
        self.assertEqual(error.exception.category,'duplicate'); self.assertEqual(writer.calls,1)
        records=list((self.root/'state/attempts').glob('*.json'))
        self.assertEqual(c.load_json(records[0])['state'],'unknown')

    def test_successful_publish_cannot_repeat(self):
        writer=FakeWriter(); draft={'kind':'feed','message':'test'}
        result=c.publish(writer,draft,True); self.assertEqual(result['id'],'999')
        with self.assertRaises(c.CoolapkError): c.publish(writer,draft,True)
        self.assertEqual(writer.calls,1)

    def test_edit_preserves_metadata_and_rejects_type_change(self):
        draft={'kind':'article','edit_id':'44','title':'new','message':'正文','original':{'id':'44','uid':'123','feedType':'feedArticle','isHtmlArticle':'1','messageCover':'https://image.coolapk.com/old.jpg','publishStatus':'1','targetType':'tag','targetId':'77','location':'Tokyo'}}
        form,_=c.validate_draft(draft)
        self.assertEqual(form['message_cover'],'https://image.coolapk.com/old.jpg')
        self.assertEqual(form['publish_status'],'1'); self.assertEqual(form['targetId'],'77'); self.assertEqual(form['location'],'Tokyo')
        with self.assertRaises(c.CoolapkError): c.validate_draft(dict(draft,kind='feed'))

    def test_upload_does_not_forward_coolapk_secrets_to_oss(self):
        image=self.root/'image.png'; Image.new('RGB',(2,2)).save(str(image))
        prepared={'data':{'fileInfo':[{'uploadFileName':'images/sample.png'}],'uploadPrepareInfo':{
            'bucket':'synthetic-bucket','endPoint':'oss-cn-shenzhen.aliyuncs.com','accessKeyId':'synthetic-key',
            'accessKeySecret':'synthetic-secret','securityToken':'synthetic-security','uploadImagePrefix':'http://image.coolapk.com'}}}
        oss=mock.Mock(); oss.put.return_value=Response()
        with mock.patch.object(self.client,'request',return_value=prepared),mock.patch.object(c.requests,'Session',return_value=oss):
            url=self.client.upload(str(image))
        self.assertEqual(url,'https://image.coolapk.com/images/sample.png')
        headers=oss.put.call_args.kwargs['headers']
        for forbidden in ('Cookie','X-App-Token','X-App-Device'): self.assertNotIn(forbidden,headers)
        self.assertFalse(oss.put.call_args.kwargs['allow_redirects'])

    def test_resume_deduplicates_and_persists_cursors(self):
        out=self.root/'rows.jsonl'
        with mock.patch.object(self.client,'call',side_effect=[{'data':[{'id':'1','entityId':'feed1'}]},{'data':[{'id':'1','entityId':'feed1'},{'id':'2','entityId':'feed2'}]}]),mock.patch.object(c.time,'sleep'):
            result=c.collect(self.client,'user-feeds',{'uid':'123'},2,str(out))
        self.assertEqual(result['count'],2)
        with mock.patch.object(self.client,'call',return_value={'data':[]}) as req,mock.patch.object(c.time,'sleep'):
            result=c.collect(self.client,'user-feeds',{'uid':'123'},1,str(out),True)
        self.assertTrue(result['complete']); self.assertEqual(req.call_args.args[1]['lastItem'],'feed2')
        self.assertEqual(req.call_args.args[1]['firstItem'],'feed1'); self.assertEqual(len(out.read_text().splitlines()),2)

    def test_redaction_covers_nested_keys_and_embedded_values(self):
        value={'token':'a','data':[{'message':'value=synthetic-private-token','accessKeySecret':'s'}]}
        clean=c.scrub(value,self.client.secret_values)
        self.assertNotIn('synthetic-private-token',json.dumps(clean)); self.assertEqual(clean['data'][0]['accessKeySecret'],'[REDACTED]')

    def test_full_body_markdown_preserves_text_links_and_images(self):
        text='完整正文'*2000
        result={'data':{'id':'42','username':'测试','message_title':'标题','message':'<p>'+text+'</p><a href="https://example.com/a">链接</a><img src="https://image.coolapk.com/a.jpg">'}}
        md=c.feed_markdown(result)
        self.assertIn(text,md); self.assertIn('[链接](https://example.com/a)',md); self.assertIn('![图片](https://image.coolapk.com/a.jpg)',md)

    def test_foreign_delete_is_stopped_before_write(self):
        self.client.uid='123'
        with mock.patch.object(self.client,'call',return_value={'data':{'id':'7','uid':'456'}}):
            with self.assertRaises(c.CoolapkError) as error: self.client.assert_owner('feed-delete','7')
        self.assertEqual(error.exception.category,'ownership')


if __name__=='__main__': unittest.main()
