"""הפקת דיבור עם BlueTTS (קוד ומודל ברישיון MIT). הקולות מבוססים על LibriTTS-R, ברישיון CC BY 4.0."""
import os
import re
import numpy as np
from scipy.signal import butter, resample_poly, sosfilt
from blue_onnx import BlueTTS

MODEL = os.environ.get('MODEL_DIR', 'model')
STYLES = os.environ.get('VOICE_DIR', 'voices/voices')
# הגיית שמות נפוצים. שמות נוספים נשמרים בקו, ב-7/Data/names.ini, ולא במאגר הציבורי
NAMES = dict(x.split('=') for x in '''אברהם=avrˈuhəm יצחק=jˈiʦxək יעקב=jˈankəv ישראל=jisrˈuəl משה=mˈɔjʃə אהרן=ˈarən דוד=dˈuvid שלמה=ʃlˈɔjmə
שלומי=ʃlˈɔjmi יוסף=jˈɔjsəf יהודה=jəhˈudə לייב=lajb חיים=xˈaim ישעיה=jəʃˈajə ירמיה=jirmˈijə יחזקאל=jəxˈɛzkl פנחס=pˈinxəs נחום=nˈuxəm מאיר=mˈajər
יונתן=jɔjnˈusn יונטי=jˈɔnti יונה=jˈɔjnə זאב=zɛjv וועלוול=vˈɛlvl ראובן=rˈuvən שמעון=ʃˈimən לוי=lˈɛjvi אשר=ˈuʃər אושר=ˈuʃər נפתלי=naftˈuli
נפתולי=naftˈuli ברוך=bˈurəx אלעזר=ɛlˈuzər אליעזר=ɛliˈɛzər אלי=ˈɛli אליהו=ɛlijˈuhi מיכל=mˈixl הערשי=hˈɛrʃi הירש=hɛrʃ צבי=ʦvi שמואל=ʃmˈiəl
מרדכי=mˈɔrdxə אלימלך=ɛlimˈɛjləx מנחם=mənˈaxəm מנדל=mˈɛndl בנימין=binjˈumin בנציון=bˈɛnʦiən שמחה=sˈimxə נתן=nˈusn מתתיהו=masisjˈuhi עקיבא=akˈivə
אפרים=ɛfrˈajəm ישכר=jisˈuxər בער=bɛr דוב=dɔv אריה=ˈarjə יקותיאל=jəkisˈiəl גדליה=ɡədˈaljə זלמן=zˈalmən פישל=fˈiʃl מענדי=mˈɛndi מוישי=mˈɔjʃi יוסי=jˈɔsi הרב=hurˈav
כהן=kɔjn'''.split())
VOWEL = re.compile('[aeiouɔɛə]')


class Narrator:
    def __init__(self, style, names=None):
        self.tts = BlueTTS(onnx_dir=f'{MODEL}/onnx', style_json=f'{STYLES}/{style}.json')
        self.sos = butter(2, 90, 'hp', fs=44100, output='sos')
        self.names = {**NAMES, **(names or {})}

    def ipa(self, text, lang):
        return re.sub('</?[a-z]+>', '', self.tts.tts.g2p.phonemize(text, lang)).strip()

    def word(self, w):
        k = re.sub('[^א-ת]', '', w)
        if k in self.names:
            return self.names[k]
        # כתיב יידי נקרא לפי כללי היידיש, וכל השאר לפי העברית
        if re.search('ע|יי|וו|.א|וי', k):
            try:
                y = self.ipa(k, 'yi')
                if len(VOWEL.findall(y)) >= max(1, len(k) // 4):
                    return y
            except ValueError:
                pass
        return self.ipa(k, 'he').replace('ʔ', '').replace('ʁ', 'r').replace('χ', 'x')

    def say(self, text, lang):
        if lang == 'nm':
            parts = [' '.join(self.word(w) for w in p.split() if re.search('[א-ת]', w)) for p in text.split(',')]
            return self.speak(', '.join(p for p in parts if p) + ',', 'yi')
        if text[-1] not in '.!?':
            text += '.'
        if lang == 'he':
            return self.speak(self.ipa(text, 'he').replace('hikˈiʃu', 'hakˈiʃu'), 'he')
        return self.speak(self.ipa(text, lang), lang)

    def speak(self, ipa, lang):
        w, _ = self.tts.synthesize(ipa, lang=lang, text_is_phonemes=True, total_step=16, cfg_scale=3.5, silence_duration=.35)
        w = sosfilt(self.sos, np.asarray(w).squeeze())
        a = np.where(abs(w) > .012)[0]
        w = w[max(0, a[0] - 1300):a[-1] + 3500]
        w = np.tanh(w / np.sqrt(np.mean(w[abs(w) > .01] ** 2)) * .21)
        return resample_poly(w * .89 / abs(w).max(), 80, 441).astype(np.float32)
