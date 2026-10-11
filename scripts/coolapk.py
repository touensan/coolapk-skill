#!/usr/bin/env python3
"""CoolAPK CLI: bounded reads, offline previews, explicit writes and upload."""
import argparse
import base64
import copy
import email.utils
import fcntl
import hashlib
import hmac
import io
import json
import os
import re
import sys
import tempfile
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

import requests
from PIL import Image
from auth import app_token, device_code
from catalog import OPS

STATE = Path(os.environ.get('COOLAPK_STATE_DIR', str(Path.home() / '.local/share/coolapk')))
CREDENTIALS = STATE / 'credentials.json'
API_ORIGINS = ('https://api.coolapk.com', 'https://api2.coolapk.com')
SECRETS = re.compile(r'^(cookie|sessid|token|.*token|.*secret|password|authorization|ddid|did|device_code|accesskeyid|accesskeysecret)$', re.I)
DDI_PATHS = {'/v6/feed/createFeed','/v6/feed/reply','/v6/feed/like','/v6/feed/likeReply'}


class CoolapkError(Exception):
    def __init__(self, message, category='local', details=None):
        super().__init__(message)
        self.category, self.details = category, details or {}


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',',':'))


def fingerprint(value):
    return hashlib.sha256(json_text(value).encode()).hexdigest()


def private_dir(path):
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(str(path), 0o700)


def save_json(path, value):
    path = Path(path).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.'+path.name+'.',dir=str(path.parent))
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as out:
            json.dump(value,out,ensure_ascii=False,indent=2)
            out.write('\n'); out.flush(); os.fsync(out.fileno())
        os.replace(tmp,str(path))
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def load_json(path):
    with open(str(Path(path).expanduser()),encoding='utf-8') as f: return json.load(f)


def scrub(value, secret_values=()):
    if isinstance(value,dict):
        return {k: '[REDACTED]' if SECRETS.match(k) else scrub(v,secret_values) for k,v in value.items()}
    if isinstance(value,list): return [scrub(v,secret_values) for v in value]
    if isinstance(value,str):
        for secret in secret_values:
            if secret and len(secret)>6: value=value.replace(secret,'[REDACTED]')
    return value


def cookie_parts(cookie):
    return dict(part.strip().split('=',1) for part in cookie.split(';') if '=' in part)


def scalar(value):
    if isinstance(value,bool): return '1' if value else '0'
    return json_text(value) if isinstance(value,(list,dict)) else str(value)


def contract(name, params):
    if name not in OPS: raise CoolapkError('未知操作；先运行 operations')
    op=OPS[name]; merged=dict(op['defaults'])
    if 'page' in op['query']: merged['page']='1'
    merged.update(params)
    extra=set(merged)-set(op['query']+op['body'])
    if name=='vote': extra={x for x in extra if not re.fullmatch(r'select_option\[\d+\]',x)}
    if extra: raise CoolapkError('不支持的参数：'+', '.join(sorted(extra)))
    missing=[k for k in op['required'] if k not in merged or str(merged[k]).strip()=='']
    if missing: raise CoolapkError('缺少参数：'+', '.join(missing))
    if 'page' in merged and int(merged['page'])<1: raise CoolapkError('page 必须大于等于 1')
    if name=='vote' and not any(re.fullmatch(r'select_option\[\d+\]',k) for k in merged):
        raise CoolapkError('至少提供一个 select_option[0] 等投票选项 ID')
    if name=='message-send' and not (merged.get('message','').strip() or merged.get('message_pic','').strip()):
        raise CoolapkError('私信文字或图片不能为空')
    if name=='product' and not (merged.get('id') or merged.get('name')): raise CoolapkError('产品需要 id 或 name')
    query={k:scalar(v) for k,v in merged.items() if k in op['query']}
    body={k:scalar(v) for k,v in merged.items() if k not in op['query']}
    return op,query,body


class Client:
    def __init__(self, credentials=CREDENTIALS, proxy=None, guest=False, origin=API_ORIGINS[0], timeout=25):
        if origin not in API_ORIGINS: raise CoolapkError('只允许固定酷安 API 主机')
        self.origin,self.timeout,self.guest=origin,timeout,guest
        self.config={} if guest else (load_json(credentials) if Path(credentials).exists() else {})
        if not isinstance(self.config,dict): raise CoolapkError('凭据文件必须是 JSON 对象')
        if self.config and (Path(credentials).stat().st_mode & 0o077): raise CoolapkError('凭据文件权限过宽，请 chmod 600 后重试')
        self.cookie=self.config.get('cookie','')
        if '\n' in self.cookie or '\r' in self.cookie: raise CoolapkError('Cookie 含换行')
        for key in ('ddid','device_code'):
            if any(ord(ch)<32 or ord(ch)==127 for ch in self.config.get(key,'')): raise CoolapkError('凭据字段含控制字符：'+key)
        parts=cookie_parts(self.cookie); self.uid=parts.get('uid','')
        self.secret_values=[v for k,v in parts.items() if SECRETS.match(k)]
        self.secret_values.extend([self.cookie,self.config.get('ddid',''),self.config.get('device_code','')])
        self.device=self.config.get('device_code') or device_code(self.uid or 'coolapk-local-guest')
        self.session=requests.Session(); self.session.trust_env=False
        proxy=proxy or self.config.get('proxy')
        if proxy:
            if urlparse(proxy).scheme not in ('socks5h','socks5','http','https'): raise CoolapkError('代理协议不支持')
            self.session.proxies={'http':proxy,'https':proxy}

    def headers(self,path):
        signed_token=app_token(self.device)
        self.secret_values.append(signed_token)
        h={'User-Agent':'Dalvik/2.1.0 (Linux; U; Android 16; 23113RKC6C Build/AQ3A.250226.002) +CoolMarket/16.2.0-2604201-universal',
           'X-App-Token':signed_token,'X-App-Device':self.device,'X-Requested-With':'XMLHttpRequest',
           'X-Sdk-Int':'36','X-Sdk-Locale':'zh-CN','X-App-Id':'com.coolapk.market','X-App-Version':'16.2.0',
           'X-App-Code':'2604201','X-App-Supported':'2604201','X-Api-Version':'16','X-Dark-Mode':'0'}
        parts=[p.strip() for p in self.cookie.split(';') if p.strip() and not p.strip().lower().startswith('ddid=')]
        ddid=self.config.get('ddid') or cookie_parts(self.cookie).get('ddid')
        if ddid and path in DDI_PATHS: parts.append('ddid='+ddid)
        if parts: h['Cookie']='; '.join(parts)
        return h

    def request(self,path,method='GET',query=None,body=None,write=False,multipart=False,files=None):
        if not re.fullmatch(r'/v6/[A-Za-z0-9_/]+',path): raise CoolapkError('API 路径不合法')
        if write and (self.guest or not self.cookie): raise CoolapkError('写入需要已登录 Cookie','login')
        for fields in (query or {},body or {}):
            self.secret_values.extend(scalar(v) for k,v in fields.items() if SECRETS.match(k))
        for attempt in range(1 if write else 2):
            try:
                args=dict(params=query or {},headers=self.headers(path),timeout=(10,self.timeout),allow_redirects=False)
                if multipart: args['files']=dict({k:(None,scalar(v)) for k,v in (body or {}).items()},**(files or {}))
                elif body is not None: args['data']=body
                r=self.session.request(method,self.origin+path,**args)
            except requests.RequestException:
                if not write and attempt==0: time.sleep(0.7); continue
                raise CoolapkError('网络请求未取得结果；写入结果可能不确定，禁止自动重试','unknown' if write else 'network')
            if 300 <= r.status_code < 400: raise CoolapkError('API 重定向已停止；未向跳转地址发送凭据','redirect')
            if r.status_code==429 and not write and attempt==0: time.sleep(1); continue
            try: result=r.json()
            except ValueError: raise CoolapkError('API 返回非 JSON；HTTP %d'%r.status_code,'unknown' if write else 'response')
            if not isinstance(result,dict): raise CoolapkError('API 返回格式异常','unknown' if write else 'response')
            message=str(result.get('message') or result.get('error') or '')
            status=result.get('status'); code=result.get('code')
            try: status=int(status) if status is not None else None
            except (ValueError,TypeError): status=None
            try: code=int(code) if code is not None else None
            except (ValueError,TypeError): code=None
            failure=not r.ok or (status is not None and (status<0 or status>=400)) or (code is not None and not 0<=code<400)
            if failure:
                category='api'
                reason=message+' '+str(result.get('messageStatus',''))+' '+str(result.get('messageExtra',''))
                if '验证码' in reason or 'captcha' in reason.lower() or result.get('captchaUrl'): category='captcha'
                elif status in (401,-10001) or r.status_code==401 or '登录' in message: category='login'
                elif r.status_code==429 or code==-415 or '频繁' in reason or 'rate_limit' in reason.lower(): category='rate-limit'
                elif write and r.status_code>=500: category='unknown'
                details={k:result[k] for k in ('status','code','forwardUrl','captchaUrl','requestHash','messageStatus','messageExtra') if k in result}
                raise CoolapkError(message or 'HTTP %d'%r.status_code,category,scrub(details,self.secret_values))
            if message and result.get('data') is None and (result.get('forwardUrl') or '验证码' in message or '登录' in message):
                raise CoolapkError(message,'captcha' if '验证码' in message else 'login')
            return result

    def call(self,name,params):
        op,q,b=contract(name,params)
        return self.request(op['path'],op['method'],q,b if op['method']=='POST' else None,op['write'],op['multipart'])

    def whoami(self):
        data=self.call('login-check',{}).get('data') or {}
        actual=str(data.get('uid') or data.get('id') or '')
        if actual in ('','0','10000') or (self.uid and actual!=self.uid): raise CoolapkError('当前登录 UID 校验失败','login')
        self.uid=actual
        return {'logged_in':True,'uid':actual,'username':data.get('username') or data.get('userName')}

    def assert_owner(self,operation,target):
        lookup={'feed-delete':'feed','reply-delete':'reply','collection-delete':'collection','collection-update':'collection'}[operation]
        entity=self.call(lookup,{'id':target}).get('data') or {}
        owner=str(entity.get('uid') or (entity.get('userInfo') or {}).get('uid') or '')
        if owner!=self.uid: raise CoolapkError('未证实目标属于当前账号，停止修改或删除','ownership')

    def upload(self,path,directory='feed',to_uid=None):
        info=image_info(path); raw=Path(info['path']).read_bytes(); filename=info['md5']+Path(path).suffix.lower()
        if hashlib.sha256(raw).hexdigest()!=info['sha256']: raise CoolapkError('图片在校验后发生变化，停止上传')
        params={'uploadBucket':'image' if directory=='feed' else 'message','uploadDir':directory,'is_anonymous':'0',
                'uploadFileList':json_text([{'name':filename,'resolution':info['resolution'],'md5':info['md5'],'hdr':0}]),
                'toUid':to_uid or self.uid,'feed_type':'feed' if directory=='feed' else ''}
        prepared=self.request('/v6/upload/ossUploadPrepare','POST',body=params,write=True).get('data') or {}
        items=prepared.get('fileInfo') or []
        if not items: raise CoolapkError('图片上传凭证缺少 fileInfo','api')
        item=items[0]
        if item.get('url'): return image_url(item['url'])
        cred=prepared.get('uploadPrepareInfo') or {}
        for k in ('bucket','endPoint','accessKeyId','accessKeySecret','securityToken'):
            if not cred.get(k): raise CoolapkError('图片上传凭证缺少 '+k,'api')
        key=item.get('uploadFileName','')
        endpoint=urlparse(cred['endPoint'] if '://' in cred['endPoint'] else 'https://'+cred['endPoint'])
        if endpoint.scheme!='https' or not endpoint.hostname or not endpoint.hostname.endswith('.aliyuncs.com') or endpoint.port not in (None,443):
            raise CoolapkError('OSS 凭据指向非预期 HTTPS 阿里云域名，停止上传')
        bucket=cred['bucket']
        if not re.fullmatch(r'[a-z0-9-]{3,63}',bucket) or not key or key.startswith('/') or '..' in key.split('/') or re.search(r'[\r\n?#]',key):
            raise CoolapkError('OSS bucket 或文件路径无效')
        url='https://'+bucket+'.'+endpoint.hostname+'/'+key
        callback=base64.b64encode(json_text({'callbackBodyType':'application/json','callbackHost':'api.coolapk.com',
                    'callbackUrl':'https://api.coolapk.com/v6/callback/mobileOssUploadSuccessCallback?checkArticleCoverResolution=0&versionCode=2102031',
                    'callbackBody':'{"bucket":${bucket},"object":${object},"hasProcess":${x:var1}}'}).encode()).decode()
        callback_var=base64.b64encode(b'{"x:var1":"false"}').decode()
        date=email.utils.formatdate(usegmt=True); md5=base64.b64encode(hashlib.md5(raw).digest()).decode()
        signed='PUT\n%s\n%s\n%s\nx-oss-callback:%s\nx-oss-callback-var:%s\nx-oss-security-token:%s\n/%s/%s'%(md5,info['mime'],date,callback,callback_var,cred['securityToken'],bucket,key)
        signature=base64.b64encode(hmac.new(cred['accessKeySecret'].encode(),signed.encode(),hashlib.sha1).digest()).decode()
        upload=requests.Session(); upload.trust_env=False; upload.proxies=dict(self.session.proxies)
        try:
            r=upload.put(url,data=raw,headers={'Authorization':'OSS '+cred['accessKeyId']+':'+signature,
                 'Content-MD5':md5,'Content-Type':info['mime'],'Date':date,'x-oss-callback':callback,
                 'x-oss-callback-var':callback_var,'x-oss-security-token':cred['securityToken']},timeout=(10,90),allow_redirects=False)
        except requests.RequestException: raise CoolapkError('图片直传未取得结果；未提交动态','upload')
        finally: upload.close()
        if not r.ok: raise CoolapkError('图片直传失败，HTTP %d；未提交动态'%r.status_code,'upload')
        return image_url(cred.get('uploadImagePrefix','http://image.coolapk.com').rstrip('/')+'/'+key)


def image_url(url):
    u=urlparse(url)
    if u.scheme not in ('http','https') or not u.hostname or not (u.hostname=='coolapk.com' or u.hostname.endswith('.coolapk.com')) or u.username or u.password:
        raise CoolapkError('发布图片必须是酷安上传后的图片地址')
    return url.replace('http://image.coolapk.com/','https://image.coolapk.com/',1)


def image_info(path):
    path=Path(path).expanduser().resolve()
    if not path.is_file() or path.stat().st_size>30*1024*1024: raise CoolapkError('图片不存在或超过本工具 30MiB 上限')
    raw=path.read_bytes()
    try:
        with Image.open(io.BytesIO(raw)) as im: size=im.size; mime=Image.MIME.get(im.format); im.verify()
    except Exception: raise CoolapkError('无效图片文件')
    if mime not in ('image/jpeg','image/png','image/gif','image/webp'): raise CoolapkError('支持 JPEG/PNG/GIF/WebP 图片')
    return {'path':str(path),'bytes':len(raw),'md5':hashlib.md5(raw).hexdigest(),'sha256':hashlib.sha256(raw).hexdigest(),'resolution':'%dx%d'%size,'mime':mime}


class MarkdownHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.parts=[]; self.links=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('script','style'): self.skip+=1
        if self.skip: return
        if tag in ('p','div','br','blockquote','li'): self.parts.append('\n')
        if tag in ('h1','h2','h3','h4'): self.parts.append('\n'+'#'*int(tag[1])+' ')
        if tag=='a': self.parts.append('['); self.links.append(a.get('href',''))
        if tag=='img': self.parts.append('\n![%s](%s)\n'%(a.get('alt','图片'),a.get('src') or a.get('data-src','')))
    def handle_endtag(self,tag):
        if tag in ('script','style'): self.skip=max(0,self.skip-1); return
        if self.skip: return
        if tag=='a' and self.links: self.parts.append(']('+self.links.pop()+')')
        if tag in ('p','div','blockquote','li','h1','h2','h3','h4'): self.parts.append('\n')
    def handle_data(self,data):
        if not self.skip: self.parts.append(data)


def markdown_body(message):
    if isinstance(message,str):
        try: models=json.loads(message)
        except ValueError: models=None
        if isinstance(models,list): return markdown_body(models)
        p=MarkdownHTML(); p.feed(message); return re.sub(r'\n{3,}','\n\n',''.join(p.parts)).strip()
    if isinstance(message,list):
        out=[]
        for m in message:
            if not isinstance(m,dict): continue
            if m.get('type')=='text': out.append(markdown_body(m.get('message','')))
            elif m.get('type')=='image': out.append('![图片](%s)'%m.get('url',''))
            else: out.append(json_text(m))
        return '\n\n'.join(out)
    return str(message or '')


def feed_id(value):
    if re.fullmatch(r'\d+',value): return value
    u=urlparse(value)
    if u.scheme not in ('http','https') or u.hostname not in ('coolapk.com','www.coolapk.com','m.coolapk.com'): raise CoolapkError('提供动态 ID 或酷安 /feed/数字 链接')
    m=re.fullmatch(r'/feed/(\d+)/?',u.path)
    if not m: raise CoolapkError('无法从链接解析动态 ID')
    return m[1]


def feed_markdown(result):
    d=result.get('data') or {}
    if not isinstance(d,dict): raise CoolapkError('未取得动态详情')
    title=d.get('message_title') or d.get('messageTitle') or d.get('title') or '酷安动态 '+str(d.get('id',''))
    user=d.get('username') or (d.get('userInfo') or {}).get('username','')
    body=markdown_body(d.get('message') or d.get('message_raw') or d.get('messageRaw') or '')
    text='# '+str(title)+'\n\n作者：'+str(user)+'\n\n来源：https://www.coolapk.com/feed/'+str(d.get('id',''))+'\n\n'+body
    for url in d.get('picArr') or []:
        if isinstance(url,str) and url not in text: text+='\n\n![配图]('+url+')'
    return text+'\n'


BASE_FORM={'id':'','message':'','type':'feed','pic':'','status':'1','publish_status':'0','location':'','long_location':'',
 'latitude':'0.0','longitude':'0.0','media_url':'','media_type':'0','media_pic':'','message_title':'','message_brief':'',
 'extra_title':'','extra_url':'','extra_key':'','extra_pic':'','extra_info':'','message_cover':'','original_type':'0',
 'is_editInDyh':'0','forwardid':'','fid':'','dyhId':'','targetType':'','productId':'','targetId':'','location_city':'',
 'location_country':'','disallow_reply':'0','vote_score':'0','replyWithForward':'0','media_info':'','insert_product_media':'0',
 'is_ks_doc':'0','goods_list_id':'','is_html_article':'0'}
OPTION_FIELDS={'targetType','targetId','publish_status','original_type','extra_url','dyhId','media_url','media_info','is_html_article','tsubid','tsubdata'}


def validate_draft(draft):
    if not isinstance(draft,dict): raise CoolapkError('草稿必须是 JSON 对象')
    allowed={'kind','message','title','body','images','cover','options','question_id','forward_id','edit_id','original','created_at'}
    if set(draft)-allowed: raise CoolapkError('草稿含未知字段：'+', '.join(sorted(set(draft)-allowed)))
    if draft.get('kind') not in ('feed','article','answer','forward'): raise CoolapkError('kind 支持 feed/article/answer/forward')
    if not isinstance(draft.get('message',''),str): raise CoolapkError('message 必须是文字')
    assets=[]
    def asset(value):
        if not isinstance(value,str) or not value: raise CoolapkError('图片路径/URL 无效')
        if urlparse(value).scheme in ('http','https'): return image_url(value)
        info=image_info(value); assets.append(info); return '<upload:'+info['sha256'][:12]+'>'
    form=copy.deepcopy(BASE_FORM); original=draft.get('original')
    if draft.get('edit_id'):
        if not isinstance(original,dict): raise CoolapkError('编辑草稿缺少 changeDetail 原始快照')
        if str(original.get('id',''))!=str(draft['edit_id']): raise CoolapkError('编辑快照 ID 不匹配')
        for k in form:
            camel=re.sub(r'_([a-z])',lambda m:m[1].upper(),k)
            for source in (k,camel):
                if original.get(source) is not None: form[k]=scalar(original[source]); break
        for k in ('province','city_code','tsubid','tsubdata'):
            camel=re.sub(r'_([a-z])',lambda m:m[1].upper(),k)
            if k in original or camel in original: form[k]=scalar(original.get(k,original.get(camel)))
        original_type=str(original.get('feedType') or original.get('feed_type') or form['type'])
        if (original_type!='feed' and form['is_html_article']!='1') or form['media_url'] or form['media_type']!='0' or form['is_html_article'] not in ('0','1'):
            raise CoolapkError('仅编辑普通动态或长图文；复杂内容停止以避免数据丢失')
        if (form['is_html_article']=='1') != (draft['kind']=='article'): raise CoolapkError('编辑不能改变普通动态/长图文类型')
        form['id']=str(draft['edit_id'])
    options=draft.get('options') or {}
    if not isinstance(options,dict) or set(options)-OPTION_FIELDS: raise CoolapkError('不支持的发布选项')
    form.update({k:scalar(v) for k,v in options.items()})
    if form['publish_status'] not in ('0','1') or form['original_type'] not in ('0','1','2','3'): raise CoolapkError('可见范围/原创声明无效')
    if form['targetType'] not in ('','tag','apk','product_phone') or bool(form['targetType'])!=bool(form['targetId']): raise CoolapkError('板块 targetType/targetId 不完整或不支持')
    if form['targetType']=='apk': form['type']='comment'
    if form['extra_url'] and urlparse(form['extra_url']).scheme not in ('http','https'): raise CoolapkError('附加链接无效')
    if form['media_url']:
        try: media=json.loads(form['media_info'])
        except ValueError: raise CoolapkError('media_info 必须是 JSON')
        if urlparse(form['media_url']).scheme not in ('http','https') or media.get('mediaType')!='video': raise CoolapkError('视频地址或 media_info 无效')
    if draft['kind']=='article':
        if not str(draft.get('title','')).strip(): raise CoolapkError('长图文标题不能为空')
        if draft.get('images'): raise CoolapkError('长图文图片应放入 body 中，不能用 images')
        models=copy.deepcopy(draft.get('body') or [{'type':'text','message':draft.get('message','')}])
        if not isinstance(models,list): raise CoolapkError('body 必须是内容模型数组')
        length=0
        for m in models:
            if not isinstance(m,dict): raise CoolapkError('正文模型格式无效')
            if m.get('type')=='text' and isinstance(m.get('message'),str): length+=len(m['message'].strip())
            elif m.get('type')=='image':
                if set(m)-{'type','url','path','description','width','height'}: raise CoolapkError('图片模型含未知字段')
                m['url']=asset(m.pop('path',None) or m.get('url',''))
            elif m.get('type') not in ('card','shareUrl','else'): raise CoolapkError('不支持的正文模型，停止以免丢失内容')
        if length<1 or length>12000: raise CoolapkError('图文正文需要 1–12000 字')
        form.update(is_html_article='1',message_title=str(draft['title']),message=json_text(models),pic='')
        if 'cover' in draft: form['message_cover']=asset(draft['cover']) if draft['cover'] else ''
    else:
        message=draft.get('message',''); images=draft.get('images') or []
        if not isinstance(images,list) or len(images)>9: raise CoolapkError('普通动态最多 9 张配图')
        if not message.strip() and not images and draft['kind']!='forward': raise CoolapkError('动态正文或图片不能为空')
        if len(message)>1000: raise CoolapkError('普通动态正文超过 1000 字')
        form['message']=message; form['pic']=','.join(asset(x) for x in images)
    if draft['kind']=='answer':
        if not re.fullmatch(r'\d+',str(draft.get('question_id',''))): raise CoolapkError('回答需要 question_id')
        form['type']='answer'; form['fid']=str(draft['question_id'])
    if draft['kind']=='forward':
        if not re.fullmatch(r'\d+',str(draft.get('forward_id',''))): raise CoolapkError('转发需要 forward_id')
        form['forwardid']=str(draft['forward_id'])
    return form,assets


def publish(client,draft,execute=False,post_token=None,retry_failed=False):
    form,assets=validate_draft(draft); path='/v6/feed/changeFeed' if draft.get('edit_id') else '/v6/feed/createFeed'
    preview={'dry_run':True,'method':'POST','path':path,'form':scrub(form),'uploads':assets,'fingerprint':fingerprint({'form':form,'assets':assets,'uid':client.uid})}
    if not execute: return preview
    client.whoami()
    if draft.get('edit_id'):
        original=client.call('feed-editable',{'id':str(draft['edit_id'])}).get('data') or {}
        if str(original.get('uid',''))!=client.uid: raise CoolapkError('编辑目标未证实属于当前账号','ownership')
        if str(original.get('enableModify',original.get('enable_modify',0)))!='1': raise CoolapkError('服务端不允许编辑此动态')
        keys=set(BASE_FORM)|{'feedType','feed_type','isHtmlArticle','messageTitle','messageCover','mediaType','mediaUrl','picArr'}
        def source_state(value):
            return {k:value[k] for k in keys if k in value}
        if source_state(original)!=source_state(draft['original']): raise CoolapkError('原动态字段已变化，请重新读取 changeDetail 并预览草稿','stale')
    private_dir(STATE/'attempts'); fp=preview['fingerprint']; record=STATE/'attempts'/(fp+'.json')
    fd=os.open(str(record.with_suffix('.lock')),os.O_CREAT|os.O_RDWR,0o600)
    with os.fdopen(fd,'w') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise CoolapkError('同一草稿正在提交，停止重复执行','duplicate')
        existing=load_json(record) if record.exists() else None
        if existing and (existing.get('state')!='failed' or not retry_failed): raise CoolapkError('此草稿已有提交记录，先检查结果；禁止重复提交','duplicate',existing)
        attempt={'fingerprint':fp,'state':'uploading','started_at':email.utils.formatdate(usegmt=True),'kind':draft['kind'],'uid':client.uid}
        save_json(record,attempt)
        try:
            resolved={}
            for a in assets:
                if image_info(a['path'])['sha256']!=a['sha256']: raise CoolapkError('图片与预览内容不同，停止上传')
                placeholder='<upload:'+a['sha256'][:12]+'>'
                if placeholder not in resolved: resolved[placeholder]=client.upload(a['path'])
            for k,v in form.items():
                for placeholder,url in resolved.items(): v=v.replace(placeholder,url)
                form[k]=v
            if post_token: form['_v2_post_token']=post_token
            attempt['state']='submitting'; save_json(record,attempt)
            result=client.request(path,'POST',body=form,write=True); data=result.get('data')
            created=str(data.get('id') or '') if isinstance(data,dict) else ''
            if not created or (draft.get('edit_id') and created!=str(draft['edit_id'])): raise CoolapkError('服务器未返回实体 ID，结果不确定；先核实个人动态列表','unknown')
            attempt.update(state='succeeded',id=created,url='https://www.coolapk.com/feed/'+created); save_json(record,attempt)
            return {'published':True,'id':created,'url':attempt['url'],'record':str(record),'data':scrub(data,client.secret_values)}
        except CoolapkError as e:
            attempt.update(state='unknown' if attempt['state']=='submitting' and e.category in ('unknown','network') else 'failed',error_category=e.category)
            save_json(record,attempt); raise


def params_from(args):
    p=load_json(args.data_file) if getattr(args,'data_file',None) else {}
    if not isinstance(p,dict): raise CoolapkError('参数文件必须是 JSON 对象')
    for pair in getattr(args,'param',[]) or []:
        if '=' not in pair: raise CoolapkError('--param 格式为 name=value')
        k,v=pair.split('=',1)
        if SECRETS.match(k): raise CoolapkError('敏感参数只能通过受限 JSON 文件传入')
        p[k]=v
    return p


def collect(client,name,params,pages,output,resume=False):
    op,q,b=contract(name,params)
    if op['write'] or 'page' not in op['query']: raise CoolapkError('collect 只允许支持 page 的读取操作')
    if not 1<=pages<=100: raise CoolapkError('单次采集 pages 范围 1–100')
    output=Path(output).expanduser().resolve(); output.parent.mkdir(parents=True,exist_ok=True); state_path=Path(str(output)+'.state.json')
    key=fingerprint({'op':name,'params':params,'uid':client.uid,'origin':client.origin})
    state={'fingerprint':key,'next_page':int(q.get('page','1')),'firstItem':'','lastItem':'','seen':[],'count':0,'complete':False}
    if resume:
        if not output.exists() or not state_path.exists(): raise CoolapkError('续采缺少输出或状态文件')
        state=load_json(state_path)
        if state['fingerprint']!=key: raise CoolapkError('续采操作/参数/账号不匹配')
        if state.get('complete'): return {'output':str(output),'count':state['count'],'complete':True}
    elif output.exists() or state_path.exists(): raise CoolapkError('输出已存在，使用 --resume 或另一个文件名')
    seen=set(state['seen']); count=state['count']; fd=os.open(str(output),os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
    os.fchmod(fd,0o600)
    if not state_path.exists(): save_json(state_path,state)
    with os.fdopen(fd,'a',encoding='utf-8') as out:
        if resume:
            for line in output.read_text(encoding='utf-8').splitlines(): seen.add(entity_key(json.loads(line)))
            count=len(seen)
        for _ in range(pages):
            current=dict(params,page=state['next_page'])
            for field in ('firstItem','lastItem'):
                if field in op['query'] and state[field]: current[field]=state[field]
            data=client.call(name,current).get('data')
            if isinstance(data,dict): data=data.get('list') or data.get('entities') or []
            if not isinstance(data,list): raise CoolapkError('分页响应不是列表；保留已保存数据')
            fresh=0
            for row in data:
                row=scrub(row,client.secret_values); keyrow=entity_key(row)
                if keyrow in seen: continue
                seen.add(keyrow); out.write(json_text(row)+'\n'); count+=1; fresh+=1
            out.flush(); os.fsync(out.fileno())
            if data:
                if not state['firstItem']: state['firstItem']=cursor(data[0])
                state['lastItem']=cursor(data[-1])
            page_digest=fingerprint(data)
            repeated=page_digest==state.get('last_page_digest')
            state.update(next_page=state['next_page']+1,seen=sorted(seen),count=count,complete=not data or repeated,last_page_digest=page_digest)
            save_json(state_path,state)
            if state['complete']: break
            time.sleep(0.8)
    return {'output':str(output),'state_file':str(state_path),'count':count,'next_page':state['next_page'],'complete':state['complete']}


def entity_key(row):
    if not isinstance(row,dict): return fingerprint(row)
    ident=row.get('entityId') or row.get('id') or row.get('uid')
    return str(row.get('entityType',''))+':'+str(ident) if ident is not None else fingerprint(row)


def cursor(row):
    if not isinstance(row,dict): return ''
    return str(row.get('entityId') or row.get('id') or row.get('uid') or '')


def output_result(value,path=None,secret_values=()):
    value=scrub(value,secret_values)
    if path:
        if isinstance(value,str):
            dest=Path(path).expanduser().resolve(); dest.parent.mkdir(parents=True,exist_ok=True)
            fd=os.open(str(dest),os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
            os.fchmod(fd,0o600)
            with os.fdopen(fd,'w',encoding='utf-8') as f: f.write(value)
        else: save_json(path,value)
        print(json.dumps({'output':str(Path(path).expanduser().resolve())},ensure_ascii=False))
    elif isinstance(value,str): print(value,end='' if value.endswith('\n') else '\n')
    else: print(json.dumps(value,ensure_ascii=False,indent=2))


def parser():
    p=argparse.ArgumentParser(description='CoolAPK CLI：读取/导出/草稿/明确执行写入')
    p.add_argument('--credentials',default=str(CREDENTIALS)); p.add_argument('--proxy'); p.add_argument('--guest',action='store_true')
    p.add_argument('--origin',choices=API_ORIGINS,default=API_ORIGINS[0]); sub=p.add_subparsers(dest='command',required=True)
    operations=sub.add_parser('operations'); operations.add_argument('filter',nargs='?',default=''); operations.add_argument('--json',action='store_true')
    sub.add_parser('whoami')
    auth=sub.add_parser('auth-import'); auth.add_argument('--cookie-file',required=True); auth.add_argument('--device-code-file'); auth.add_argument('--ddid-file')
    read=sub.add_parser('read'); read.add_argument('id_or_url'); read.add_argument('--format',choices=['markdown','json'],default='markdown'); read.add_argument('--output'); read.add_argument('--post-token-file')
    search=sub.add_parser('search'); search.add_argument('query'); search.add_argument('--type',default='feed'); search.add_argument('--page',type=int,default=1); search.add_argument('--output')
    for cmd in ('call','collect'):
        c=sub.add_parser(cmd); c.add_argument('operation'); c.add_argument('--param',action='append',default=[]); c.add_argument('--data-file'); c.add_argument('--output',required=cmd=='collect')
        if cmd=='call': c.add_argument('--execute',action='store_true')
        else: c.add_argument('--pages',type=int,default=1); c.add_argument('--resume',action='store_true')
    draft=sub.add_parser('draft'); draft.add_argument('--kind',choices=['feed','article','answer','forward'],default='feed'); draft.add_argument('--title'); draft.add_argument('--text-file',required=True)
    draft.add_argument('--image',action='append',default=[]); draft.add_argument('--cover'); draft.add_argument('--question-id'); draft.add_argument('--forward-id'); draft.add_argument('--edit-id'); draft.add_argument('--options-file'); draft.add_argument('--output',required=True)
    pub=sub.add_parser('publish'); pub.add_argument('--draft',required=True); pub.add_argument('--execute',action='store_true'); pub.add_argument('--post-token-file'); pub.add_argument('--retry-failed',action='store_true'); pub.add_argument('--output')
    for cmd in ('upload','avatar'):
        u=sub.add_parser(cmd); u.add_argument('image'); u.add_argument('--execute',action='store_true'); u.add_argument('--output')
        if cmd=='upload': u.add_argument('--dir',choices=['feed','message'],default='feed'); u.add_argument('--to-uid')
    return p


def main():
    args=parser().parse_args(); client=None
    try:
        if args.command=='operations':
            selected={k:v for k,v in OPS.items() if args.filter in k}
            if args.json: output_result(selected)
            else:
                for name,op in sorted(selected.items()): print('%-27s %-5s %-5s %s'%(name,'WRITE' if op['write'] else 'READ',op['method'],op['path']))
            return 0
        if args.command=='auth-import':
            cookie=Path(args.cookie_file).read_text().strip()
            if not cookie_parts(cookie).get('SESSID'): raise CoolapkError('Cookie 缺少 SESSID')
            new={'cookie':cookie}
            if args.device_code_file: new['device_code']=Path(args.device_code_file).read_text().strip()
            if args.ddid_file: new['ddid']=Path(args.ddid_file).read_text().strip()
            private_dir(STATE); fd,tmp=tempfile.mkstemp(dir=str(STATE)); os.close(fd); save_json(tmp,new)
            try:
                client=Client(tmp,args.proxy); result=client.whoami(); save_json(args.credentials,new)
            finally: os.unlink(tmp)
        else:
            client=Client(args.credentials,args.proxy,args.guest,args.origin)
            if args.command=='whoami': result=client.whoami()
            elif args.command=='read':
                params={'id':feed_id(args.id_or_url)}
                if args.post_token_file: params['_v2_post_token']=Path(args.post_token_file).read_text().strip()
                raw=client.call('feed',params); result=raw if args.format=='json' else feed_markdown(raw)
            elif args.command=='search': result=client.call('search',{'searchValue':args.query,'type':args.type,'page':args.page})
            elif args.command=='call':
                params=params_from(args); op,q,b=contract(args.operation,params)
                if op['write'] and not args.execute:
                    result={'dry_run':True,'operation':args.operation,'method':op['method'],'path':op['path'],'query':q,'form':scrub(b),'multipart':op['multipart']}
                else:
                    if op['write']:
                        client.whoami()
                        if args.operation in ('feed-delete','reply-delete','collection-delete','collection-update'): client.assert_owner(args.operation,params['id'])
                    result=client.call(args.operation,params)
            elif args.command=='collect': result=collect(client,args.operation,params_from(args),args.pages,args.output,args.resume); args.output=None
            elif args.command=='draft':
                text=Path(args.text_file).read_text(encoding='utf-8'); result={'kind':args.kind,'message':text,'images':[str(Path(x).expanduser().resolve()) for x in args.image],'created_at':email.utils.formatdate(usegmt=True)}
                if args.title: result['title']=args.title
                if args.cover: result['cover']=args.cover
                if args.kind=='article':
                    result.pop('images'); result['body']=[{'type':'text','message':text}]+[{'type':'image','path':str(Path(x).expanduser().resolve())} for x in args.image]
                for field in ('question_id','forward_id','edit_id'):
                    val=getattr(args,field)
                    if val: result[field]=val
                if args.options_file: result['options']=load_json(args.options_file)
                if args.edit_id:
                    result['original']=client.call('feed-editable',{'id':args.edit_id}).get('data')
                    if args.kind=='feed' and not args.image:
                        original=result['original'] or {}
                        pics=original.get('picArr')
                        if not isinstance(pics,list): pics=[x for x in str(original.get('pic') or '').split(',') if x]
                        result['images']=pics
                validate_draft(result)
            elif args.command=='publish':
                post=Path(args.post_token_file).read_text().strip() if args.post_token_file else None
                result=publish(client,load_json(args.draft),args.execute,post,args.retry_failed)
            elif args.command in ('upload','avatar'):
                info=image_info(args.image)
                if not args.execute: result={'dry_run':True,'operation':args.command,'image':info}
                else:
                    client.whoami()
                    if args.command=='upload': result={'uploaded':True,'url':client.upload(args.image,args.dir,args.to_uid)}
                    else: result=client.request('/v6/account/changeAvatar','POST',write=True,multipart=True,files={'imgFile':(Path(args.image).name,Path(args.image).read_bytes(),info['mime'])})
            else: raise CoolapkError('未知命令')
        output_result(result,getattr(args,'output',None),client.secret_values if client else ()); return 0
    except CoolapkError as e:
        output_result({'ok':False,'category':e.category,'message':str(e),'details':e.details},secret_values=client.secret_values if client else ()); return 2
    except (OSError,ValueError,KeyError,TypeError) as e:
        output_result({'ok':False,'category':'local','message':'本地输入或文件错误：'+type(e).__name__}); return 2


if __name__=='__main__': sys.exit(main())
