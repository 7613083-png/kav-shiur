"""הקריין האוטומטי: קורא את התוכנית שהאתר השאיר בקו, מקליט טקסט חדש, מרכיב תפריטים ומעלה.
הפלט גלוי לכולם ב-GitHub, ולכן אין להדפיס בו שמות, מספרים או טקסטים."""
import io, json, os, re, sys, urllib.parse, urllib.request, uuid, wave

API = 'https://www.call2all.co.il/ym/api/'
TOKEN = os.environ['YEMOT_TOKEN']
VOICES = {'michael': 'michael_narrateur', 'jonathan': 'jonathan_radio', 'david': 'david_profond'}
HERE = os.path.dirname(os.path.abspath(__file__))


def post(method, data, headers=None):
    req = urllib.request.Request(API + method, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def call(method, **p):
    return json.loads(post(method, urllib.parse.urlencode({'token': TOKEN, **p}).encode()))


def text(path):
    r = call('GetTextFile', what='ivr2:' + path)
    if r.get('responseStatus') != 'OK':
        if 'not' in str(r.get('message', '')).lower():
            return ''
        raise SystemExit('read failed')
    return r.get('contents') or ''


def write(path, contents):
    if call('UploadTextFile', what='ivr2:' + path, contents=contents).get('responseStatus') != 'OK':
        raise SystemExit('write failed')


def upload(path, audio):
    b = uuid.uuid4().hex
    parts = b''.join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                     for k, v in (('token', TOKEN), ('path', 'ivr2:/' + path), ('convertAudio', '1')))
    body = parts + f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="v.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + audio + f'\r\n--{b}--\r\n'.encode()
    r = json.loads(post('UploadFile', body, {'Content-Type': 'multipart/form-data; boundary=' + b}))
    if r.get('responseStatus') != 'OK':
        raise SystemExit('upload failed')


def load_plan():
    t = text('Data/plan.ini')
    p = json.loads(t) if t else {}
    return p if p.get('items') and not p.get('done') else None


def queue():
    # הודעות כתובות שפורסמו באתר וממתינות לקריין
    return [x for x in text('Data/say.ini').split() if re.fullmatch(r'1/\d+\.tts', x)]


def messages(todo):
    import numpy as np
    from narrate import Narrator
    site = json.loads(text('Data/site.ini'))
    mus = site['mus']
    music = wav(f"Data/bank-{mus['id']}.wav") if mus.get('id') and mus.get('all') else None
    n = Narrator(VOICES[site['nv']], json.loads(text('Data/names.ini') or '{}'))
    for path in todo:
        t = text(path).strip()
        if t:
            y = n.say(t, 'he')
            x = np.concatenate([np.zeros(6400, np.float32), y, np.zeros(9600, np.float32)])
            if music is not None:
                low = mus['vol'] / 100
                hi = min(.7, low * 2.2)
                end = len(x) / 8000
                x = x + np.resize(music, len(x)) * np.interp(np.arange(len(x)) / 8000, [0, .3, .5, .8, end - 1.2, end - .8, end], [0, hi, hi, low, low, hi, 0])
            audio = pack(x)
            # ההודעה נמחקה או שונתה בינתיים: אין להחזיר אותה
            if text(path).strip() == t:
                call('FileAction', action='delete', what='ivr2:' + path)
                try:
                    upload(path[:-3] + 'wav', audio)
                except BaseException:
                    write(path, t)
                    raise
        write('Data/say.ini', '\n'.join(x for x in queue() if x != path) + '\n')
    print('messages narrated', len(todo))


def wav(path):
    import numpy as np
    w = wave.open(io.BytesIO(post('DownloadFile', urllib.parse.urlencode({'token': TOKEN, 'path': 'ivr2:/' + path}).encode())))
    return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def pack(x):
    import numpy as np
    f = io.BytesIO()
    w = wave.open(f, 'wb')
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
    w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    w.close()
    return f.getvalue()


def main():
    plan = load_plan()
    todo = queue()
    if '--check' in sys.argv:
        out = os.environ.get('GITHUB_OUTPUT')
        line = 'work=' + ('yes' if plan or todo else 'no')
        print(line)
        if out:
            open(out, 'a').write(line + '\n')
        return
    if todo:
        messages(todo)
    if not plan:
        return print('nothing to do')
    from concurrent.futures import ThreadPoolExecutor
    import numpy as np

    bank = json.load(open(os.path.join(HERE, 'bank.json')))
    free = json.loads(text('Data/free.ini') or '{}')
    need = {s for q in plan['items'].values() for s in q if s not in bank['michael']}
    audio = {}
    for v, style in VOICES.items():
        have = free.setdefault(v, {})
        miss = sorted(need - set(have))
        audio[v] = wav(f'Data/free-{v}.wav') if have else np.zeros(0, np.float32)
        if miss:
            from narrate import Narrator
            n = Narrator(style, json.loads(text('Data/names.ini') or '{}'))
            for s in miss:
                y = n.say(s[3:], s[:2])
                have[s] = [round(len(audio[v]) / 8000, 4), round(len(y) / 8000, 4)]
                audio[v] = np.concatenate([audio[v], y, np.zeros(1600, np.float32)])
            upload(f'Data/free-{v}.wav', pack(audio[v]))
            print('voice', v, 'new clips', len(miss))
    write('Data/free.ini', json.dumps(free, ensure_ascii=False))

    v, mus = plan['nv'], plan['mus']
    base = wav(f'Data/bank6-{v}.wav')
    own = {n: wav(f'Data/{n}2.wav') for n in ('open', 'about', 'full') if any(n in q for q in plan['items'].values())}
    music = wav(f"Data/bank-{mus['id']}.wav") if mus.get('id') else None

    def mix(key, seq):
        # הפתיח המלא הוא הפקה מוכנה, ורק מבזק יכול לבוא לפניו
        if seq[-1] == 'full':
            return pack(np.concatenate(([render(key, seq[:-1])] if len(seq) > 1 else []) + [own['full']]))
        return pack(render(key, seq))

    def render(key, seq):
        main_menu = key == 'M1000.wav'
        m = music if music is not None and (mus.get('all') or main_menu) else None
        # הפתיח וההסבר מגיעים מוכנים עם המוזיקה שלהם, ומנגינת הרקע מתחילה אחריהם
        head = own.get(seq[0], np.zeros(0, np.float32))
        lead = (1.4 if main_menu and not len(head) else .5) if m is not None else .15
        out = [np.zeros(int(lead * 8000), np.float32)]
        for s in seq:
            if s in own:
                continue
            src, (a, d) = (base, bank[v][s]) if s in bank[v] else (audio[v], free[v][s])
            out += [src[int(a * 8000):int((a + d) * 8000)], np.zeros(960, np.float32)]
        x = np.concatenate(out); end = len(x) / 8000
        x = np.concatenate([x, np.zeros(int((1.6 if m is not None else .2) * 8000), np.float32)])
        if m is not None:
            low = mus['vol'] / 100; hi = min(.7, low * 2.2); t = np.arange(len(x)) / 8000
            env = np.interp(t, [0, .3, max(.31, lead - .4), max(.32, lead), end - .2, end + .2, len(x) / 8000], [0, hi, hi, low, low, hi, 0])
            x = x + np.resize(m, len(x)) * env
        return np.concatenate([head, x])

    ready = {k: mix(k, q) for k, q in plan['items'].items()}
    now = load_plan()
    if not now or now['rev'] != plan['rev']:
        return print('plan changed, next run will handle it')
    # העלאה שנייה מעבירה לארכיון את הטקסט שלצד ההקלטה. אין למחוק אותו: בקו המחיקה מסירה גם את ההקלטה
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda i: (upload(*i), upload(*i)), ready.items()))
    now = load_plan()
    if now and now['rev'] == plan['rev']:
        write('Data/plan.ini', json.dumps({**plan, 'done': True}, ensure_ascii=False))
    print('menus updated', len(ready))


main()
