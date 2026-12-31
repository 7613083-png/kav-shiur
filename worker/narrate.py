"""הפקת דיבור עם BlueTTS (קוד ומודל ברישיון MIT). הקולות מבוססים על LibriTTS-R, ברישיון CC BY 4.0."""
import os
import numpy as np
from scipy.signal import butter, resample_poly, sosfilt
from blue_onnx import BlueTTS

MODEL = os.environ.get('MODEL_DIR', 'model')
STYLES = os.environ.get('VOICE_DIR', 'voices/voices')


class Narrator:
    def __init__(self, style):
        self.tts = BlueTTS(onnx_dir=f'{MODEL}/onnx', style_json=f'{STYLES}/{style}.json')
        self.sos = butter(2, 90, 'hp', fs=44100, output='sos')

    def say(self, text, lang):
        if text[-1] not in '.!?':
            text += '.'
        w, _ = self.tts.synthesize(text, lang=lang, total_step=16, cfg_scale=3.5, silence_duration=.35)
        w = sosfilt(self.sos, np.asarray(w).squeeze())
        a = np.where(abs(w) > .012)[0]
        w = w[max(0, a[0] - 1300):a[-1] + 3500]
        w = np.tanh(w / np.sqrt(np.mean(w[abs(w) > .01] ** 2)) * .21)
        return resample_poly(w * .89 / abs(w).max(), 80, 441).astype(np.float32)
