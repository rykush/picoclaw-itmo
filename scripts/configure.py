#!/usr/bin/env python3
import getpass, json, os, re, sys, subprocess, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'

def fail(msg):
    raise SystemExit(msg)

def request(api, path, key, proxy='', payload=None):
    # curl receives secrets over stdin, never through command line arguments.
    args = {'url': api+path, 'header': 'Authorization: Bearer '+key}
    lines = [f'{k} = {json.dumps(v, ensure_ascii=False)}' for k,v in args.items()]
    lines += ['proxy = '+json.dumps(proxy), 'noproxy = '+json.dumps('' if proxy else '*')]
    if payload is not None:
        lines += ['header = "Content-Type: application/json"', 'data = '+json.dumps(json.dumps(payload,ensure_ascii=True))]
    p = subprocess.run(['curl','-q','--config','-','--silent','--max-time','90','--connect-timeout','15','--write-out','\n%{http_code}'], input='\n'.join(lines)+'\n', text=True, capture_output=True)
    if p.returncode: return 0, None
    body, _, code = p.stdout.rpartition('\n')
    try: result = json.loads(body)
    except ValueError: result = None
    return int(code), result

def main():
    os.umask(0o077)
    print('Freepay: сверь адрес API с кабинетом Freepay.')
    API = (input('HTTPS Base URL [https://api.freepay.space/v1]: ').strip() or 'https://api.freepay.space/v1').rstrip('/')
    u = urllib.parse.urlsplit(API)
    if u.scheme != 'https' or not u.hostname or u.username or u.password or u.query or u.fragment or any(c.isspace() for c in API): fail('Нужен корректный HTTPS Base URL без секретов.')
    if input('Это точный адрес API из твоего кабинета/настроек? [yes/NO]: ').lower().strip() != 'yes': fail('Сначала проверь адрес API.')
    print('До запуска cron: установи жёсткий лимит ключа у провайдера, если доступен; иначе выдели отдельный небольшой предоплаченный баланс без автопополнения. Не используй основной баланс без подтверждения ограничений.')
    budget=input('Подтверждённый жёсткий лимит/отдельный баланс (в токенах; Enter если отсутствует): ').strip()
    if budget and (not budget.isdecimal() or int(budget)<=0): fail('Нужен положительный целочисленный лимит.')
    key=getpass.getpass('Freepay API key (ввод скрыт): ').strip()
    if not key or any(c in key for c in '\r\n'): fail('Неверный ключ.')
    proxy=''
    code,result=request(API,'/models',key)
    print('Прямой запрос /models: HTTP',code)
    if code in (0,403,407,502,503,504):
        if input('Использовать разрешённый сервисом внешний HTTP-прокси? [yes/NO]: ').strip().lower()=='yes':
            proxy=getpass.getpass('HTTP proxy URL (ввод скрыт): ').strip()
            pu=urllib.parse.urlsplit(proxy)
            if pu.scheme!='http' or not pu.hostname or not pu.port or pu.path not in ('','/') or pu.query or pu.fragment or any(c.isspace() for c in proxy): fail('Ожидается http://[user:password@]host:port; только внешний прокси.')
            code,result=request(API,'/models',key,proxy)
            print('Запрос /models через прокси: HTTP',code)
    if code in (0,401,403,407,429): fail('API недоступен/не авторизован/лимит. Секреты не выводятся.')
    models = result.get('data',[]) if isinstance(result,dict) and code==200 else []
    models=[m for m in models if isinstance(m,dict) and isinstance(m.get('id'),str)]
    if models:
        print('Доступные идентификаторы моделей:')
        for m in models: print(' ',m['id'])
    else: print('Каталог моделей не получен; вводи точный API model ID из кабинета.')
    model=input('Точный API model ID (рекомендуется DeepSeek Flash): ').strip()
    if not model or (models and model not in {m['id'] for m in models}): fail('Укажи точный идентификатор из списка.')
    match=next((m for m in models if m['id']==model),{})
    context=match.get('context_length') or match.get('context_window')
    if not isinstance(context,int):
        c=input('Контекстное окно модели по документации провайдера (число; Enter если неизвестно): ').strip()
        context=int(c) if c.isdecimal() else None
    if context is not None and context<64000: fail('Для задания нужен контекст >=64000.')
    if context is None: print('ВНИМАНИЕ: размер контекста не подтверждён.')
    payload={'model':model,'messages':[{'role':'user','content':'Call the tool probe with value ITMO. Do not answer in text.'}], 'max_tokens':512, 'tools':[{'type':'function','function':{'name':'probe','description':'Test tool','parameters':{'type':'object','properties':{'value':{'type':'string'}},'required':['value']}}}]}
    code,res=request(API,'/chat/completions',key,proxy,payload)
    print('Тест tools: HTTP',code)
    if code!=200 or not isinstance(res,dict): fail('Тест модели не пройден; конфигурация не сохранена.')
    msg=res['choices'][0]['message']; calls=msg.get('tool_calls') or []
    ok=False
    for call in calls:
        f=call.get('function',{})
        try: a=json.loads(f.get('arguments','{}'))
        except (ValueError,TypeError): continue
        if f.get('name')=='probe' and isinstance(a,dict) and a.get('value')=='ITMO': ok=True
    if not ok: fail('Модель не вернула ожидаемый tool_call. Попробуй другую модель.')
    print('Первый тест tool calling пройден; usage:',res.get('usage',{}))
    token = getpass.getpass('Telegram BotFather token (ввод скрыт): ').strip()
    if not re.fullmatch(r'\d+:[A-Za-z0-9_-]{20,}', token): raise SystemExit('Неверный формат токена Telegram.')
    telegram_proxy = getpass.getpass('Telegram HTTP proxy URL (Enter для прямого подключения, ввод скрыт): ').strip()
    if telegram_proxy:
        pu = urllib.parse.urlsplit(telegram_proxy)
        if pu.scheme != 'http' or not pu.hostname or not pu.port or pu.path not in ('', '/') or pu.query or pu.fragment or any(c.isspace() for c in telegram_proxy):
            fail('Нужен корректный HTTP-прокси Telegram.')
    owner = input('Твой числовой Telegram User ID: ').strip()
    if not re.fullmatch(r'[1-9]\d{3,19}', owner): raise SystemExit('Нужен положительный числовой ID, не @username.')
    cfg = {'version':3,'agents':{'defaults':{'workspace':'/data/workspace','model_name':'research','max_tokens':2048,'temperature':0.2,'max_tool_iterations':6,'restrict_to_workspace':True}},
        'model_list':[{'model_name':'research','provider':'openai','model':model,'api_base':API,'api_keys':[key],'request_timeout':90, **({'proxy': proxy} if proxy else {})}],
        'channel_list':{'telegram':{'enabled':True,'type':'telegram','allow_from':[owner],'settings':{'token':token,'use_markdown_v2':False, **({'proxy':telegram_proxy} if telegram_proxy else {})}}},
        'session':{'dm_scope':'per-channel-peer'},'gateway':{'host':'127.0.0.1','port':18790},'heartbeat':{'enabled':False},
        'tools':{'exec':{'enabled':True,'allow_remote':True,'enable_deny_patterns':True},'web':{'enabled':True,'duckduckgo':{'enabled':True}},'cron':{'enabled':False,'allow_command':False,'command_allowed_remotes':[]}}}
    DATA.mkdir(mode=0o700,exist_ok=True)
    # Atomic replacement; no secrets are printed or stored in source files.
    tmp=DATA/'config.json.tmp'; tmp.write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n'); tmp.chmod(0o600); tmp.replace(DATA/'config.json')
    meta={'model':model,'context_length':context,'provider':'Freepay','proxy_enabled':bool(proxy),'hard_limit_tokens_user_confirmed':int(budget) if budget else None,'budget_verified_via_api':False,'probe_usage':res.get('usage',{})}
    (DATA/'model-info.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('Конфигурация сохранена. Модель:',model)
    print('Cron и heartbeat отключены; мониторинг через systemd не обращается к LLM.')

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError,TypeError,IndexError) as e: sys.exit('Ошибка настройки: '+type(e).__name__+'. Секреты не выводятся.')
